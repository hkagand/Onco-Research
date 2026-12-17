"""Paired within-structure TA1 redocking with the same ligand and Vina settings."""
import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from align_receptor import align_receptor, transform_prepared_pose_frame
from benchmark_ensemble import MAX_EVALS, RETAIN, SCRIPTS, SEEDS, read_rows, write_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("reference", "alternative", "ligand_ccd", "vina", "output"):
        parser.add_argument(argument, type=Path)
    parser.add_argument("--common-box", action="store_true")
    args = parser.parse_args()
    args.output.mkdir()
    folders = {}
    for pdb_id, structure in (("6WVR", args.reference), ("5SYF", args.alternative)):
        folder = args.output / pdb_id
        folders[pdb_id] = folder
        subprocess.run([sys.executable, str(SCRIPTS / "prepare_6wvr.py"), str(structure),
                        str(args.ligand_ccd), str(folder), "--pdb-id", pdb_id], check=True)
        subprocess.run([str(Path(sys.executable).parent / "mk_prepare_receptor.py"),
                        "--read_pdb", str(folder / "receptor.pdb"),
                        "-o", str(folder / "receptor"), "-p", "-x"], check=True)

    if len({(folder / "ligand.pdbqt").read_bytes() for folder in folders.values()}) != 1:
        raise ValueError("The starting ligand must match across receptor structures")

    if args.common_box:
        alignment = align_receptor(args.reference, args.alternative)
        transform_prepared_pose_frame(folders["5SYF"], alignment)
        (args.output / "alignment.json").write_text(json.dumps(alignment, indent=2) + "\n")
        (args.output / "common_box.txt").write_bytes((folders["6WVR"] / "box.txt").read_bytes())

    def dock(task):
        folder, seed = task
        config = args.output / "common_box.txt" if args.common_box else folder / "box.txt"
        receptor_name = "receptor_aligned.pdbqt" if args.common_box and folder.name == "5SYF" else "receptor.pdbqt"
        with (folder / f"seed_{seed}.log").open("w") as log:
            subprocess.run([str(args.vina.resolve()), "--receptor", str(folder / receptor_name),
                            "--ligand", str(folder / "ligand.pdbqt"), "--config", str(config),
                            "--seed", str(seed), "--exhaustiveness", "16", "--max_evals", str(MAX_EVALS),
                            "--num_modes", str(RETAIN), "--energy_range", "5", "--cpu", "1",
                            "--out", str(folder / f"seed_{seed}.pdbqt")],
                           stdout=log, stderr=subprocess.STDOUT, check=True)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(dock, [(folder, seed) for folder in folders.values() for seed in SEEDS]))

    rows = []
    summary = []
    for pdb_id, folder in folders.items():
        evaluation = folder / "evaluation"
        subprocess.run([sys.executable, str(SCRIPTS / "evaluate_poses.py"), str(folder), str(evaluation),
                        *(str(folder / f"seed_{seed}.pdbqt") for seed in SEEDS)], check=True)
        receptor_rows = read_rows(evaluation / "poses.csv")
        rows.extend(dict(pdb=pdb_id, **row) for row in receptor_rows)
        for seed in SEEDS:
            poses = [row for row in receptor_rows if row["run"] == f"seed_{seed}"]
            top = next(row for row in poses if row["rank"] == "1")
            best = min(poses, key=lambda row: float(row["rmsd_angstrom"]))
            summary.append(dict(pdb=pdb_id, seed=seed, poses=len(poses),
                                top1_rmsd=top["rmsd_angstrom"], top1_hit=top["within_2a"],
                                best_rmsd=best["rmsd_angstrom"], any_hit=best["within_2a"]))
    write_rows(args.output / "summary.csv", summary)
    write_rows(args.output / "poses.csv", rows)


if __name__ == "__main__":
    main()
