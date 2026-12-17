"""Compare one and four ligand conformers at the same capped search budget."""
import argparse
import csv
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CONFORMERS = (771, 1772, 2749, 3811)
SEEDS = (1031, 2087, 3067, 4021, 5059, 6073)
MAX_EVALS = 40000
RETAIN = 9
SCRIPTS = Path(__file__).resolve().parent


def read_rows(path):
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


def write_rows(path, rows):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("structure", "ligand_ccd", "vina", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    args.output.mkdir()
    conformers = {seed: args.output / f"conformer_{seed}" for seed in CONFORMERS}
    for seed, folder in conformers.items():
        subprocess.run([sys.executable, str(SCRIPTS / "prepare_6wvr.py"), str(args.structure),
                        str(args.ligand_ccd), str(folder), "--conformer-seed", str(seed)], check=True)
    base = conformers[CONFORMERS[0]]
    for other in conformers.values():
        if (other / "box.txt").read_bytes() != (base / "box.txt").read_bytes():
            raise ValueError("Search box differs across conformers")
    ligand_hashes = {(folder / "ligand.pdbqt").read_bytes() for folder in conformers.values()}
    if len(ligand_hashes) != len(CONFORMERS):
        raise ValueError("Expected distinct ligand conformer files")
    receptor = base / "receptor"
    subprocess.run([str(Path(sys.executable).parent / "mk_prepare_receptor.py"), "--read_pdb",
                    str(receptor.with_suffix(".pdb")), "-o", str(receptor), "-p", "-x"], check=True)
    tasks = [(arm, seed, c) for arm, candidates in (
        ("single", CONFORMERS[:1]), ("ensemble", CONFORMERS))
        for seed in SEEDS for c in candidates]

    def search(task):
        arm, seed, c = task
        folder = conformers[c]
        name = f"{arm}_{seed}_{c}"
        pose = folder / f"{name}.pdbqt"
        with (folder / f"{name}.log").open("w") as log:
            subprocess.run([str(args.vina.resolve()), "--receptor", str(receptor.with_suffix(".pdbqt")),
                            "--ligand", str(folder / "ligand.pdbqt"), "--config", str(base / "box.txt"),
                            "--seed", str(seed), "--exhaustiveness", "16" if arm == "single" else "4",
                            "--max_evals", str(MAX_EVALS), "--num_modes", str(RETAIN),
                            "--energy_range", "5", "--cpu", "1", "--out", str(pose)],
                           stdout=log, stderr=subprocess.STDOUT, check=True)
        return task, pose

    with ThreadPoolExecutor(max_workers=4) as pool:
        looked_up = dict(pool.map(search, tasks))
    all_poses = []
    for c, folder in conformers.items():
        subset = {pose.stem: task for task, pose in looked_up.items() if task[2] == c}
        evaluation = folder / "evaluated"
        subprocess.run([sys.executable, str(SCRIPTS / "evaluate_poses.py"), str(folder),
                        str(evaluation), *(str(folder / f"{name}.pdbqt") for name in subset)],
                       stdout=subprocess.DEVNULL, check=True)
        for row in read_rows(evaluation / "poses.csv"):
            arm, seed, _ = subset[row["run"]]
            all_poses.append(dict(arm=arm, seed=seed, conformer=c, **row))

    summary = []
    for arm in ("single", "ensemble"):
        for seed in SEEDS:
            pool = sorted((row for row in all_poses if row["arm"] == arm and row["seed"] == seed),
                          key=lambda row: (float(row["vina_score"]), row["conformer"], int(row["rank"])))
            retained = pool[:RETAIN]
            closest = min(retained, key=lambda row: float(row["rmsd_angstrom"]))
            first = retained[0]
            summary.append(dict(arm=arm, seed=seed, generated=len(pool), retained=len(retained),
                                top1_rmsd=first["rmsd_angstrom"], top1_score=first["vina_score"],
                                top1_hit=first["within_2a"], retained_best_rmsd=closest["rmsd_angstrom"],
                                retained_hit=int(any(row["within_2a"] == "1" for row in retained)),
                                all_hit=int(any(row["within_2a"] == "1" for row in pool)),
                                top1_run=first["run"], top1_pose=first["rank"]))
    write_rows(args.output / "summary.csv", summary)
    write_rows(args.output / "poses.csv", all_poses)
    settings = dict(conformers=CONFORMERS, search_seeds=SEEDS, max_evals_per_search=MAX_EVALS,
                    exhaustiveness_single=16, exhaustiveness_per_conformer=4,
                    final_pose_limit=RETAIN, comparison="matched nominal ceiling, not runtime")
    (args.output / "settings.json").write_text(json.dumps(settings, indent=2)+"\n")
    for row in summary:
        print(row, flush=True)


if __name__ == "__main__":
    main()
