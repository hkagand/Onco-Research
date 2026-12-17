"""Prepare a chain B taxol holo-structure redocking benchmark."""
import argparse
import hashlib
import json
from pathlib import Path

import gemmi
import numpy as np
from meeko import MoleculePreparation, PDBQTWriterLegacy
from rdkit import Chem
from rdkit.Chem import AllChem


def ligand_from_ccd(path):
    block = gemmi.cif.read_file(str(path)).sole_block()
    atoms = block.get_mmcif_category("_chem_comp_atom.")
    bonds = block.get_mmcif_category("_chem_comp_bond.")
    molecule = Chem.RWMol()
    atom_ids = {}
    coords = []
    for i, name in enumerate(atoms["atom_id"]):
        atom = Chem.Atom(atoms["type_symbol"][i])
        atom.SetFormalCharge(int(atoms["charge"][i]))
        atom.SetProp("ccd_atom_id", name)
        atom_ids[name] = molecule.AddAtom(atom)
        coords.append(tuple(float(atoms[f"pdbx_model_Cartn_{axis}_ideal"][i]) for axis in "xyz"))
    orders = {"SING": Chem.BondType.SINGLE, "DOUB": Chem.BondType.DOUBLE,
              "TRIP": Chem.BondType.TRIPLE}
    for a, b, order in zip(bonds["atom_id_1"], bonds["atom_id_2"], bonds["value_order"]):
        molecule.AddBond(atom_ids[a], atom_ids[b], orders[order])
    molecule = molecule.GetMol()
    Chem.SanitizeMol(molecule)
    conformer = Chem.Conformer(molecule.GetNumAtoms())
    conformer.Set3D(True)
    for i, point in enumerate(coords):
        conformer.SetAtomPosition(i, point)
    molecule.AddConformer(conformer, assignId=True)
    Chem.AssignStereochemistryFrom3D(molecule)
    return molecule


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("structure", "ligand_ccd", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--conformer-seed", type=int, default=771)
    parser.add_argument("--pdb-id", choices=("6WVR", "5SYF"), default="6WVR")
    args = parser.parse_args()
    structure = gemmi.read_structure(str(args.structure))
    structure.remove_alternative_conformations()
    target = [residue for residue in structure[0]["B"] if residue.name == "TA1"]
    if len(target) != 1:
        raise ValueError("Expected one TA1 residue on author chain B")
    observed = {atom.name: tuple(atom.pos) for atom in target[0] if atom.element.name != "H"}

    molecule = ligand_from_ccd(args.ligand_ccd)
    heavy = [atom for atom in molecule.GetAtoms() if atom.GetAtomicNum() > 1]
    heavy_ids = [atom.GetProp("ccd_atom_id") for atom in heavy]
    if set(heavy_ids) != set(observed):
        raise ValueError("Experimental and CCD heavy-atom sets differ")
    if sum(atom.GetChiralTag() != Chem.ChiralType.CHI_UNSPECIFIED for atom in heavy) != 11:
        raise ValueError("Unexpected TA1 stereo assignment")
    xyz = np.array([observed[name] for name in heavy_ids])
    center = (xyz.min(axis=0) + xyz.max(axis=0)) / 2
    size = np.maximum(xyz.max(axis=0) - xyz.min(axis=0) + 10, 18)

    reference = Chem.RemoveHs(molecule)
    for i, point in enumerate(xyz):
        reference.GetConformer().SetAtomPosition(i, point)
    # Keep the ideal CCD stereochemistry, but regenerate 3D independently.
    molecule.RemoveAllConformers()
    parameters = AllChem.ETKDGv3()
    parameters.randomSeed = args.conformer_seed
    if AllChem.EmbedMolecule(molecule, parameters) < 0:
        raise ValueError("Independent ligand conformer failed")
    opt = AllChem.MMFFOptimizeMolecule(molecule, maxIters=1000)
    if opt != 0:
        raise ValueError(f"MMFF conformer optimization did not converge: {opt}")
    setups = MoleculePreparation().prepare(molecule)
    if len(setups) != 1:
        raise ValueError("Expected one ligand setup")
    pdbqt, ok, message = PDBQTWriterLegacy.write_string(setups[0], add_index_map=True)
    if not ok:
        raise ValueError(message)

    args.output.mkdir()
    structure.remove_hydrogens()
    structure.remove_waters()
    structure.remove_ligands_and_waters()
    structure.write_pdb(str(args.output / "receptor.pdb"))
    (args.output / "ligand.pdbqt").write_text(pdbqt)
    writer = Chem.SDWriter(str(args.output / "reference.sdf"))
    writer.write(reference)
    writer.close()
    config = {f"center_{key}": round(float(val), 4) for key, val in zip("xyz", center)}
    config.update({f"size_{key}": round(float(val), 4) for key, val in zip("xyz", size)})
    (args.output / "box.txt").write_text("".join(f"{k} = {v}\n" for k, v in config.items()))
    details = {"pdb": args.pdb_id, "author_chain": "B", "ligand": "TA1",
               "reference_heavy_atoms": len(heavy_ids), "ccd_atom_ids": heavy_ids,
               "heavy_atom_indices_1based": [atom.GetIdx()+1 for atom in heavy],
               "box": config, "conformer_seed": args.conformer_seed,
               "input_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                                for path in (args.structure, args.ligand_ccd)}}
    (args.output / "preparation.json").write_text(json.dumps(details, indent=2) + "\n")
    print(details["reference_heavy_atoms"], "heavy atoms", config)


if __name__ == "__main__":
    main()
