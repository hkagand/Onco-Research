"""Audit whether existing screens can test the frozen four-drug panel."""
import argparse
import csv
import hashlib
import math
from collections import Counter, defaultdict
from pathlib import Path

from audit_multidrug import DOSE_WINDOW
from common_auc import write
from prepare_ctrp import canonical, keyed, table

PILOT_WINDOW = (0.002, 0.01)
ALIASES = {
    "Paclitaxel": ("paclitaxel", "taxol"),
    "SN-38": ("sn38", "7ethyl10hydroxycamptothecin"),
    "Dactinomycin": ("dactinomycin", "actinomycin d", "cosmegen"),
    "Romidepsin": ("romidepsin", "fk228", "depsipeptide", "istodax"),
}


def candidates(labels):
    labels = set(labels)
    result = {}
    for drug, aliases in ALIASES.items():
        keys = {canonical(alias) for alias in aliases}
        result[drug] = sorted(label for label in labels if canonical(label) in keys)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("ctrp", "ccle", "gcsi_inventory", "gcsi_rds", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    args.output.mkdir()
    lower, upper = DOSE_WINDOW
    compounds_file = "v20.meta.per_compound.txt"
    experiments_file = "v20.meta.per_experiment.txt"
    responses_file = "v20.data.per_cpd_avg.txt"
    with table(args.ctrp, compounds_file) as reader:
        compounds = keyed(reader, "master_cpd_id")
    with table(args.ctrp, experiments_file) as reader:
        experiments = keyed(reader, "experiment_id", ["master_ccl_id"])

    ctrp_hits = candidates(row["cpd_name"] for row in compounds.values())
    selected = {cid: drug for cid, row in compounds.items()
                for drug, names in ctrp_hits.items() if row["cpd_name"] in names}
    curves = defaultdict(set)
    with (args.ctrp / responses_file).open(newline="") as file:
        reader = csv.reader(file, delimiter="\t")
        fields = next(reader)
        experiment, cid, dose, response = (fields.index(name) for name in
            ("experiment_id", "master_cpd_id", "cpd_conc_umol", "cpd_expt_avg_log2"))
        for row in reader:
            if row[cid] not in selected:
                continue
            try:
                concentration, measured = float(row[dose]), float(row[response])
            except ValueError:
                continue
            if concentration > 0 and math.isfinite(concentration) and math.isfinite(measured):
                curves[row[cid], row[experiment]].add(concentration)

    grid_counts = Counter()
    pilot_lines = defaultdict(set)
    raw_lines, eligible_lines = defaultdict(set), defaultdict(set)
    raw_curves, eligible_curves = Counter(), Counter()
    for (cid, experiment), doses in curves.items():
        line = experiments[experiment]["master_ccl_id"]
        drug = selected[cid]
        raw_lines[drug].add(line)
        raw_curves[drug] += 1
        inside = sum(lower <= dose <= upper for dose in doses)
        eligible = min(doses) <= lower and max(doses) >= upper and inside >= 2
        grid_counts[cid, tuple(sorted(doses)), inside, eligible] += 1
        pilot_lower, pilot_upper = PILOT_WINDOW
        if min(doses) <= pilot_lower and max(doses) >= pilot_upper and sum(
            pilot_lower <= dose <= pilot_upper for dose in doses
        ) >= 2:
            pilot_lines[drug].add(line)
        if eligible:
            eligible_lines[drug].add(line)
            eligible_curves[drug] += 1

    with args.ccle.open(newline="") as file:
        ccle = list(csv.DictReader(file))
    with args.gcsi_inventory.open(newline="") as file:
        gcsi = {row["compound"]: int(row["experiments"]) for row in csv.DictReader(file)}
    ccle_hits = candidates(row["Compound"] for row in ccle)
    gcsi_hits = candidates(gcsi)
    rows = []
    for drug in ALIASES:
        rows.append(dict(source="CTRPv2", drug=drug, labels="; ".join(ctrp_hits[drug]),
                         compound_ids="; ".join(sorted(cid for cid in selected if selected[cid] == drug)),
                         response_records=raw_curves[drug], cell_lines=len(raw_lines[drug]),
                         eligible_curves=eligible_curves[drug], eligible_lines=len(eligible_lines[drug])))
        matched = [row for row in ccle if row["Compound"] in ccle_hits[drug]]
        rows.append(dict(source="CCLE 2015", drug=drug, labels="; ".join(ccle_hits[drug]),
                         compound_ids="", response_records=len(matched),
                         cell_lines=len({row["CCLE Cell Line Name"] for row in matched}),
                         eligible_curves="", eligible_lines=""))
        rows.append(dict(source="gCSI", drug=drug, labels="; ".join(gcsi_hits[drug]),
                         compound_ids="", response_records=sum(gcsi[label] for label in gcsi_hits[drug]),
                         cell_lines="", eligible_curves="", eligible_lines=""))
    write(args.output / "coverage.csv", rows, list(rows[0]))
    grids = [dict(compound_id=cid, drug=selected[cid], doses_um="; ".join(map(str, doses)),
                  doses_in_window=inside, eligible=int(eligible), curves=count)
             for (cid, doses, inside, eligible), count in sorted(grid_counts.items())]
    write(args.output / "ctrp_dose_grids.csv", grids,
          ["compound_id", "drug", "doses_um", "doses_in_window", "eligible", "curves"])
    overlaps = [
        dict(panel=panel,
             raw_lines=len(set.intersection(*(raw_lines[drug] for drug in drugs))),
             frozen_window_lines=len(set.intersection(*(eligible_lines[drug] for drug in drugs))),
             paclitaxel_pilot_window_lines=len(set.intersection(*(pilot_lines[drug] for drug in drugs))))
        for panel, drugs in (("Paclitaxel + SN-38", ("Paclitaxel", "SN-38")), ("all four", ALIASES))
    ]
    write(args.output / "ctrp_overlap.csv", overlaps, list(overlaps[0]))
    inventories = (("CTRPv2", {row["cpd_name"] for row in compounds.values()}),
                   ("CCLE 2015", {row["Compound"] for row in ccle}), ("gCSI", gcsi))
    write(args.output / "compound_inventories.csv",
          [dict(source=source, compound=label) for source, labels in inventories
           for label in sorted(labels)], ["source", "compound"])
    paths = [args.ctrp / name for name in (compounds_file, experiments_file, responses_file)]
    paths.extend((args.ccle, args.gcsi_inventory, args.gcsi_rds))
    with (args.output / "source_sha256.txt").open("w") as output:
        for path in paths:
            with path.open("rb") as file:
                output.write(f"{hashlib.file_digest(file, 'sha256').hexdigest()}  {path.name}\n")


if __name__ == "__main__":
    main()
