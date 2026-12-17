"""Align the 5SYF binding pocket to 6WVR using matched beta-tubulin C-alpha atoms."""
import gemmi
import numpy as np
from rdkit import Chem

POCKET_RADIUS = 8.0


def pocket(chain):
    ligand = next(residue for residue in chain if residue.name == "TA1")
    ligand_xyz = np.array([tuple(atom.pos) for atom in ligand if atom.element.name != "H"])
    anchors = {}
    for residue in chain.get_polymer():
        ca = residue.find_atom("CA", "*")
        if ca and any(
            np.min(np.linalg.norm(ligand_xyz - tuple(atom.pos), axis=1)) <= POCKET_RADIUS
            for atom in residue if atom.element.name != "H"
        ):
            anchors[str(residue.seqid), residue.name] = tuple(ca.pos)
    return ligand_xyz, anchors


def align_receptor(reference_path, alternative_path):
    reference = gemmi.read_structure(str(reference_path))
    alternative = gemmi.read_structure(str(alternative_path))
    for structure in (reference, alternative):
        structure.remove_alternative_conformations()
    reference_ligand, reference_anchors = pocket(reference[0]["B"])
    alternative_ligand, alternative_anchors = pocket(alternative[0]["B"])
    keys = sorted(reference_anchors.keys() & alternative_anchors.keys())
    if len(keys) < 12:
        raise ValueError("Too few matching pocket anchors")
    fixed = np.array([reference_anchors[key] for key in keys])
    moving = np.array([alternative_anchors[key] for key in keys])
    x, y = moving - moving.mean(0), fixed - fixed.mean(0)
    u, _, vt = np.linalg.svd(x.T @ y)
    correction = np.eye(3)
    correction[-1, -1] = np.linalg.det(u @ vt)
    rotation = u @ correction @ vt
    translation = fixed.mean(0) - moving.mean(0) @ rotation
    aligned = moving @ rotation + translation
    rmsd = float(np.sqrt(np.mean(np.sum((aligned - fixed) ** 2, axis=1))))
    if rmsd > 2:
        raise ValueError(f"Pocket alignment RMSD too high: {rmsd:.3f} Å")

    box_center = (reference_ligand.min(0) + reference_ligand.max(0)) / 2
    box_size = np.maximum(np.ptp(reference_ligand, axis=0) + 10, 18)
    margin = float(np.min(box_size / 2 - np.abs(alternative_ligand @ rotation + translation - box_center)))
    if margin < 1:
        raise ValueError(f"Aligned reference ligand has inadequate box margin: {margin:.3f} Å")

    return dict(anchor_radius_angstrom=POCKET_RADIUS, matched_anchors=keys,
                anchor_rmsd_angstrom=rmsd, alternative_box_margin_angstrom=margin,
                rotation=rotation.tolist(), translation=translation.tolist())

def transform_prepared_pose_frame(folder, alignment):
    """Move only coordinates, preserving the original receptor preparation."""
    rotation = np.array(alignment["rotation"])
    translation = np.array(alignment["translation"])
    receptor = folder / "receptor.pdbqt"
    transformed = []
    for line in receptor.read_text().splitlines(keepends=True):
        if line.startswith(("ATOM  ", "HETATM")):
            xyz = np.array([float(line[i:i + 8]) for i in (30, 38, 46)])
            coordinates = "".join(f"{value:8.3f}" for value in xyz @ rotation + translation)
            line = line[:30] + coordinates + line[54:]
        transformed.append(line)
    (folder / "receptor_aligned.pdbqt").write_text("".join(transformed))

    path = folder / "reference.sdf"
    molecule = Chem.MolFromMolFile(str(path), removeHs=False)
    conformer = molecule.GetConformer()
    for index, xyz in enumerate(conformer.GetPositions() @ rotation + translation):
        conformer.SetAtomPosition(index, xyz)
    with Chem.SDWriter(str(path)) as writer:
        writer.write(molecule)
