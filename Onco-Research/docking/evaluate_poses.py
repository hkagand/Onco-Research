"""Report symmetry-corrected in-place heavy-atom RMSD for Vina poses."""
import argparse
import csv
import json
from pathlib import Path

from rdkit import Chem
from rdkit.Chem import rdMolAlign


def poses(path):
    lines = path.read_text().splitlines()
    coordinates = {}
    score = None
    for line in lines:
        if line.startswith("MODEL"):
            coordinates = {}
            score = None
        elif line.startswith("REMARK VINA RESULT:"):
            score = float(line.split()[3])
        elif line.startswith(("ATOM  ", "HETATM")):
            coordinates[int(line[6:11])] = tuple(float(line[i:i+8]) for i in (30, 38, 46))
        elif line.startswith("ENDMDL"):
            if score is None or not coordinates:
                raise ValueError(f"Incomplete pose in {path}")
            yield score, coordinates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("poses", nargs="+", type=Path)
    parser.add_argument("--scoring", choices=("vina", "vinardo"), default="vina")
    args = parser.parse_args()
    details = json.loads((args.prepared / "preparation.json").read_text())
    atom_ids = details["heavy_atom_indices_1based"]
    reference = Chem.SDMolSupplier(str(args.prepared / "reference.sdf"))[0]
    if reference is None or reference.GetNumAtoms() != len(atom_ids):
        raise ValueError("Reference structure could not be read")
    numbers = [int(n) for line in (args.prepared / "ligand.pdbqt").read_text().splitlines()
               if line.startswith("REMARK INDEX MAP ") for n in line.split()[3:]]
    indices = dict(zip(numbers[::2], numbers[1::2], strict=True))
    serials = [indices[atom] for atom in atom_ids]
    rows = []
    args.output.mkdir()
    for path in args.poses:
        with Chem.SDWriter(str(args.output / f"{path.stem}.sdf")) as writer:
            for rank, (score, coordinates) in enumerate(poses(path), 1):
                mol = Chem.Mol(reference)
                for i, serial in enumerate(serials):
                    mol.GetConformer().SetAtomPosition(i, coordinates[serial])
                rmsd = rdMolAlign.CalcRMS(mol, reference)
                mol.SetDoubleProp("In_place_RMSD_A", rmsd)
                mol.SetDoubleProp(f"{args.scoring}_score", score)
                writer.write(mol)
                rows.append({"run": path.stem, "rank": rank, f"{args.scoring}_score": score,
                             "rmsd_angstrom": rmsd, "within_2a": int(rmsd <= 2)})
    if not rows:
        raise ValueError("No Vina poses found")
    with (args.output / "poses.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
