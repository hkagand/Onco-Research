"""Rescore two matched-budget Vina pose pools without moving coordinates."""
import argparse
import csv
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluate_poses import poses

SCORE = re.compile(r"Estimated Free Energy of Binding\s*:\s*(-?\d+(?:\.\d+)?)")


def read_csv(path):
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


def write_csv(path, rows):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("vina", "initial", "alternative", "initial_metrics", "alternative_metrics", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    cases = []
    for seed, root, metrics in ((771, args.initial, args.initial_metrics),
                               (1772, args.alternative, args.alternative_metrics)):
        for row in read_csv(metrics):
            ligand = root / (row["run"] + ".pdbqt")
            blocks = re.findall(r"^MODEL[^\n]*\n(.*?)^ENDMDL", ligand.read_text(), re.M | re.S)
            rank = int(row["rank"])
            score, _ = list(poses(ligand))[rank - 1]
            if score != float(row["vina_score"]):
                raise ValueError(f"Pose ordering differs in {ligand}")
            cases.append((seed, row, blocks[rank - 1]))

    with TemporaryDirectory(prefix="onco-rescore-") as temp:
        def score_case(item):
            sequence, (seed, row, block) = item
            fixed = Path(temp) / f"{sequence}.pdbqt"
            fixed.write_text(block)
            scores = {}
            for method in ("vina", "vinardo"):
                result = subprocess.run([
                    str(args.vina.resolve()), "--receptor", str(args.initial / "receptor.pdbqt"),
                    "--ligand", str(fixed), "--config", str(args.initial / "box.txt"),
                    "--score_only", "--scoring", method, "--cpu", "1",
                ], capture_output=True, text=True, check=True)
                match = SCORE.search(result.stdout)
                if not match:
                    raise ValueError(f"Missing {method} score: {row}")
                scores[f"{method}_fixed"] = float(match[1])
            return dict(conformer_seed=seed, **row, **scores)

        with ThreadPoolExecutor(max_workers=4) as pool:
            result = list(pool.map(score_case, enumerate(cases)))
    summary = []
    for scope, cohort in [("all", result)] + [
            (str(seed), [row for row in result if row["conformer_seed"] == seed])
            for seed in (771, 1772)]:
        for score in ("vina_fixed", "vinardo_fixed"):
            ordered = sorted(cohort, key=lambda r: r[score])
            closest = min(ordered, key=lambda r: float(r["rmsd_angstrom"]))
            summary.append(dict(scope=scope, scoring=score, poses=len(cohort),
                                near_poses=sum(int(r["within_2a"]) for r in cohort),
                                top_run=ordered[0]["run"], top_pose=ordered[0]["rank"],
                                top_rmsd=ordered[0]["rmsd_angstrom"],
                                closest_rmsd=closest["rmsd_angstrom"],
                                closest_position=ordered.index(closest)+1))
    args.output.mkdir()
    write_csv(args.output / "fixed_scores.csv", result)
    write_csv(args.output / "summary.csv", summary)
    for row in summary:
        print(row)


if __name__ == "__main__":
    main()
