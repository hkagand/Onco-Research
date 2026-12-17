"""Vary center and dimensions independently in the aligned 5SYF frame."""
import argparse
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np
from rdkit import Chem

from benchmark_ensemble import MAX_EVALS, RETAIN, SCRIPTS, SEEDS, read_rows, write_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("prepared_common_box_run", "vina", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run = args.prepared_common_box_run
    prepared = run / "5SYF"
    receptor = prepared / "receptor_aligned.pdbqt"
    ligand = prepared / "ligand.pdbqt"
    reference = prepared / "reference.sdf"
    box_file = run / "common_box.txt"
    common = {key.strip(): float(value) for key, value in
              (line.split("=") for line in box_file.read_text().splitlines())}
    xyz = Chem.MolFromMolFile(str(reference)).GetConformer().GetPositions()
    centers = {"common": [common[f"center_{axis}"] for axis in "xyz"],
               "local": (xyz.max(axis=0) + xyz.min(axis=0)) / 2}
    sizes = {"common": [common[f"size_{axis}"] for axis in "xyz"],
             "local": np.maximum(np.ptp(xyz, axis=0) + 10, 18)}
    args.output.mkdir()
    metadata = {"input_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                                 for path in (receptor, ligand, reference, box_file)}, "boxes": {}}
    jobs = []
    for center, size in product(centers, sizes):
        arm = f"{center}_center_{size}_size"
        folder = args.output / arm
        folder.mkdir()
        config = {f"{key}_{axis}": round(float(value), 4)
                  for key, values in (("center", centers[center]), ("size", sizes[size]))
                  for axis, value in zip("xyz", values)}
        margin = float(np.min(np.array(sizes[size]) / 2 - np.abs(xyz - centers[center])))
        if margin < 1:
            raise ValueError(f"Reference ligand too close to box boundary: {arm}")
        metadata["boxes"][arm] = dict(**config, reference_margin_angstrom=margin)
        (folder / "box.txt").write_text("".join(f"{key} = {value}\n" for key, value in config.items()))
        jobs.extend((folder, seed) for seed in SEEDS)
    (args.output / "settings.json").write_text(json.dumps(metadata, indent=2) + "\n")

    def dock(job):
        folder, seed = job
        pose = folder / f"seed_{seed}.pdbqt"
        with pose.with_suffix(".log").open("w") as log:
            subprocess.run([str(args.vina.resolve()), "--receptor", str(receptor),
                            "--ligand", str(ligand), "--config", str(folder / "box.txt"),
                            "--seed", str(seed), "--exhaustiveness", "16", "--max_evals", str(MAX_EVALS),
                            "--num_modes", str(RETAIN), "--energy_range", "5", "--cpu", "1",
                            "--out", str(pose)], stdout=log, stderr=subprocess.STDOUT, check=True)

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(dock, jobs))

    summary = []
    all_poses = []
    for arm in metadata["boxes"]:
        folder = args.output / arm
        evaluation = folder / "evaluation"
        subprocess.run([sys.executable, str(SCRIPTS / "evaluate_poses.py"), str(prepared),
                        str(evaluation), *(str(folder / f"seed_{seed}.pdbqt") for seed in SEEDS)],
                       stdout=subprocess.DEVNULL, check=True)
        poses = read_rows(evaluation / "poses.csv")
        all_poses.extend(dict(arm=arm, **pose) for pose in poses)
        for seed in SEEDS:
            candidates = [pose for pose in poses if pose["run"] == f"seed_{seed}"]
            top = next(pose for pose in candidates if pose["rank"] == "1")
            best = min(candidates, key=lambda pose: float(pose["rmsd_angstrom"]))
            summary.append(dict(arm=arm, seed=seed, poses=len(candidates),
                                top1_rmsd=top["rmsd_angstrom"], top1_hit=top["within_2a"],
                                best_rmsd=best["rmsd_angstrom"], any_hit=best["within_2a"]))
    write_rows(args.output / "summary.csv", summary)
    write_rows(args.output / "poses.csv", all_poses)


if __name__ == "__main__":
    main()
