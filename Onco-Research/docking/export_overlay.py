"""Export a fixed-frame ligand overlay for the offline research viewer."""
import argparse
import json
from pathlib import Path

from rdkit import Chem


def read_pose(file):
    mol = Chem.SDMolSupplier(str(file))[0]
    if mol is None:
        raise ValueError(f"Unreadable SDF: {file}")
    return mol


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("reference", "predicted", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    reference, predicted = read_pose(args.reference), read_pose(args.predicted)
    if Chem.MolToSmiles(reference) != Chem.MolToSmiles(predicted):
        raise ValueError("Reference and predicted ligands differ")
    data = {
        "bonds": [[b.GetBeginAtomIdx(), b.GetEndAtomIdx()] for b in reference.GetBonds()],
        "reference": reference.GetConformer().GetPositions().round(3).tolist(),
        "predicted": predicted.GetConformer().GetPositions().round(3).tolist(),
        "run": args.predicted.stem,
    }
    args.output.write_text("const dockingPoseData = " + json.dumps(data) + ";\n")


if __name__ == "__main__":
    main()
