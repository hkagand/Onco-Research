"""Audit an authorized trial linkage manifest and emit aggregate readiness counts."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

TEMPLATE = Path(__file__).with_name("external_trial_manifest_template.csv")
BINARY = {"0", "1"}


def audit(path, trial):
    with TEMPLATE.open() as template:
        columns = next(csv.reader(template))
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != columns:
            raise ValueError("Use the exact manifest header.")
        rows = []
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError("A manifest row has the wrong number of fields.")
            rows.append({key: value.strip() for key, value in row.items()})

    participants = Counter(row["participant_code"] for row in rows if row["participant_code"])
    samples = Counter(row["rnaseq_sample_code"] for row in rows if row["rnaseq_sample_code"])
    issues, allocation = Counter(), Counter()
    eligible = 0
    for row in rows:
        person, sample = row["participant_code"], row["rnaseq_sample_code"]
        bev = row["bevacizumab_assigned"]
        checks = {
            "missing_linkage_key": not person or not sample,
            "duplicate_participant": participants[person] > 1,
            "duplicate_expression_sample": samples[sample] > 1,
            "pretreatment_unconfirmed": row["pretreatment"] != "1",
            "rna_qc_unconfirmed": row["rna_qc"] != "1",
            "tnbc_unconfirmed": row["tnbc"] != "1",
            "carboplatin_assignment_unavailable": row["carboplatin_assigned"] not in BINARY,
            "bevacizumab_assignment_incompatible": bev not in BINARY if trial == "calgb40603" else bev != "",
            "pcr_unavailable": row["pcr"] not in BINARY,
        }
        issues.update(key for key, failed in checks.items() if failed)
        if not any(checks.values()):
            eligible += 1
            allocation[f"carboplatin_{row['carboplatin_assigned']}_bevacizumab_{bev or 'not_randomized'}"] += 1
    return dict(trial=trial, total_rows=len(rows), eligible_rows=eligible,
                issue_counts=dict(sorted(issues.items())), allocation_counts=dict(sorted(allocation.items())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--trial", required=True, choices=("calgb40603", "geparsixto"))
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.manifest, args.trial), indent=2))
    except ValueError as error:
        parser.exit(1, f"Manifest audit stopped: {error}\n")
