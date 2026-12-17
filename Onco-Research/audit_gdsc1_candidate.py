"""Compute fitted-metadata upper bounds for GDSC1 as a new external cohort."""
import argparse
import csv
import hashlib
import math
from collections import defaultdict
from itertools import product
from pathlib import Path

from common_auc import records, write
from prepare_ctrp import canonical
from prepare_paclitaxel import records as workbook_rows
from prepare_two_drug_auc import LOWER, UPPER

TARGETS = ("paclitaxel", "sn38")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("workbook", "metadata", "expression", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("prior_cohorts", nargs="+", type=Path)
    args = parser.parse_args()
    prior = {row["donor_id"] for path in args.prior_cohorts for row in records(path) if row["donor_id"]}
    mapping = defaultdict(list)
    for row in records(args.metadata):
        if row["SangerModelID"]:
            mapping[row["SangerModelID"]].append(row)
    with args.expression.open(newline="") as file:
        reader = csv.reader(file)
        next(reader)
        expressed = {row[0] for row in reader}

    sets, bounds = defaultdict(set), defaultdict(set)
    for row in workbook_rows(args.workbook):
        name = canonical(row["DRUG_NAME"])
        if name not in TARGETS:
            continue
        assert row["DATASET"] == "GDSC1"
        drug = (name, row["DRUG_ID"])
        if not row["SANGER_MODEL_ID"]:
            continue
        sets[drug].add(row["SANGER_MODEL_ID"])
        try:
            low, high = float(row["MIN_CONC"]), float(row["MAX_CONC"])
        except ValueError:
            continue
        if math.isfinite(low) and math.isfinite(high):
            bounds[drug, low, high].add(row["SANGER_MODEL_ID"])

    def select(sanger_ids):
        return [mapping[key][0] for key in sanger_ids if len(mapping[key]) == 1
                and mapping[key][0]["ModelID"] in expressed and mapping[key][0]["PatientID"]]

    rows = []
    union = set()
    for pac, sn in product(*(sorted(key for key in sets if key[0] == name) for name in TARGETS)):
        both = sets[pac] & sets[sn]
        cover = []
        for drug in (pac, sn):
            cover.append({sid for (key, low, high), sids in bounds.items()
                          if key == drug and low <= LOWER and high >= UPPER for sid in sids})
        end = set.intersection(*cover)
        matched = select(end)
        novel = {row["PatientID"] for row in matched} - prior
        union.update(novel)
        all_novel = {row["PatientID"] for row in select(both)} - prior
        rows.append(dict(paclitaxel_id=pac[1], sn38_id=sn[1], paired_lines=len(both),
                         paired_endpoint_lines=len(end), matched_endpoint_lines=len(matched),
                         novel_donors_endpoint_upper_bound=len(novel),
                         novel_donors_ignoring_dose_upper_bound=len(all_novel)))

    args.output.mkdir()
    write(args.output / "paired_coverage.csv", rows, list(rows[0]))
    write(args.output / "union_donors.csv",
          [dict(novel_donors_endpoint_upper_bound=len(union))],
          ["novel_donors_endpoint_upper_bound"])
    grids = [dict(drug=key[0], drug_id=key[1], minimum_um=low, maximum_um=high, lines=len(sids))
             for (key, low, high), sids in sorted(bounds.items())]
    write(args.output / "reported_bounds.csv", grids, list(grids[0]))
    with (args.output / "inputs_sha256.txt").open("w") as output:
        for path in [args.workbook, args.metadata, args.expression, *args.prior_cohorts]:
            with path.open("rb") as file:
                label = str(path) if path in args.prior_cohorts else path.name
                output.write(f"{hashlib.file_digest(file, 'sha256').hexdigest()}  {label}\n")


if __name__ == "__main__":
    main()
