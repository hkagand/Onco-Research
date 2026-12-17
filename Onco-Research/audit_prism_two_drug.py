"""Audit same-screen PRISM coverage without inspecting model performance."""
import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from common_auc import partial_auc, records, write
from prepare_two_drug_auc import LOWER, UPPER

FILES = {
    "primary": "primary-screen-replicate-collapsed-treatment-info.csv",
    "treatments": "secondary-screen-replicate-collapsed-treatment-info.csv",
    "response": "secondary-screen-replicate-collapsed-logfold-change.csv",
    "cells": "secondary-screen-cell-line-info.csv",
    "readme": "secondary-screen-readme.txt",
}
COMPOUNDS = {"1080": "BRD-K62008436-001-22-1", "1494": "BRD-K89561498-001-01-7"}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("downloads", "metadata", "expression", "previous", "output"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--azd7762", action="store_true", help="Audit AZD7762 and tanespimycin")
    cli.add_argument("--exclude-donors", nargs="*", type=Path, default=[])
    args = cli.parse_args()
    compounds = ({"1022": "BRD-K86525559-001-07-8", "1026": "BRD-K81473043-001-14-6"}
                 if args.azd7762 else COMPOUNDS)
    upper = .02 if args.azd7762 else UPPER
    release = json.loads((args.downloads / "release.json").read_text())
    if release["version"] != 4:
        raise ValueError("Expected PRISM release version 4")
    manifest = {row["name"]: row for row in release["files"]}
    sources, receipts = {}, []
    for role, name in FILES.items():
        entry = manifest[name]
        path = args.downloads / str(entry["id"])
        with path.open("rb") as file:
            md5 = hashlib.file_digest(file, "md5").hexdigest()
        if md5 != entry["computed_md5"]:
            raise ValueError(f"Checksum mismatch: {name}")
        sources[role] = path
        receipts.append(dict(file=name, md5=md5, url=entry["download_url"]))

    ids = {value.rsplit("-", 3)[0] for value in compounds.values()}
    grids = {}
    for role in ("primary", "treatments"):
        for row in records(sources[role]):
            if row["broad_id"].rsplit("-", 3)[0] in ids:
                key = (role, row["name"], row["broad_id"], row["screen_id"])
                grids.setdefault(key, set()).add(float(row["dose"]))
    grid_rows = [dict(table=key[0], name=key[1], compound_id=key[2], screen=key[3],
                      doses_um=";".join(map(str, sorted(doses))))
                 for key, doses in sorted(grids.items())]
    treatments = records(sources["treatments"])
    columns = {drug: {row["column_name"]: float(row["dose"]) for row in treatments
                     if row["broad_id"] == cid and row["screen_id"] == "HTS002"}
               for drug, cid in compounds.items()}
    if any(not values for values in columns.values()):
        raise ValueError("Expected both treatment batches in HTS002")
    cells = {row["row_name"]: row for row in records(sources["cells"])}
    patients = {row["ModelID"]: row["PatientID"].strip() for row in records(args.metadata)}
    with args.expression.open(newline="") as file:
        reader = csv.reader(file)
        next(reader)
        expression = {row[0] for row in reader}
    gdsc_donors = {row["donor_id"] for row in records(args.previous / "training.csv")}
    ctrp_donors = {row["donor_id"] for row in records(args.previous / "cohort.csv") if row["donor_id"]}
    ctrp_donors.update(row["donor_id"] for path in args.exclude_donors
                       for row in records(path) if row["donor_id"])
    counts, labels, audit = Counter(), [], []
    with sources["response"].open(newline="") as file:
        reader = csv.reader(file)
        header = {value: i for i, value in enumerate(next(reader))}
        indices = {drug: [(header[col], dose) for col, dose in links.items()] for drug, links in columns.items()}
        for row in reader:
            cell = cells.get(row[0], {})
            model = cell.get("depmap_id", "")
            if not model:
                continue
            auc = {}
            for drug, links in indices.items():
                values = {}
                for index, dose in links:
                    if row[index] in ("", "NA"):
                        continue
                    value = float(row[index])
                    if math.isfinite(value):
                        values.setdefault(dose, []).append(2 ** value)
                auc[drug] = partial_auc(values, LOWER, upper)
            donor = patients.get(model, "")
            if any(value is None for value in auc.values()):
                status = "missing_paired_window"
            elif cell["passed_str_profiling"] != "TRUE":
                status = "str_unconfirmed"
            elif not donor or model not in expression:
                status = "missing_donor_or_expression"
            elif donor in gdsc_donors:
                status = "gdsc_training_donor"
            elif donor in ctrp_donors:
                status = "ctrp_previous_donor"
            else:
                status = "new_donor"
            counts[status] += 1
            audit.append(dict(model_id=model, donor_id=donor, status=status))
            if status in ("ctrp_previous_donor", "new_donor") or (
                args.azd7762 and status == "gdsc_training_donor"
            ):
                labels.extend(dict(model_id=model, drug_id=drug, auc=value[0], doses_in_window=value[1])
                              for drug, value in auc.items())

    args.output.mkdir()
    write(args.output / "sources.csv", receipts, list(receipts[0]))
    write(args.output / "dose_grids.csv", grid_rows, list(grid_rows[0]))
    write(args.output / "cohort.csv", audit, list(audit[0]))
    write(args.output / "eligible_labels.csv", labels, ["model_id", "drug_id", "auc", "doses_in_window"])
    write(args.output / "coverage.csv",
          [dict(status=status, lines=count) for status, count in sorted(counts.items())], ["status", "lines"])


if __name__ == "__main__":
    main()
