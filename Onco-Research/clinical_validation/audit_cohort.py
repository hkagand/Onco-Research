"""Summarize cohort readiness without exporting row-level research data."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

TEMPLATE = Path(__file__).with_name("cohort_template.csv")
REQUIRED = (
    "research_case_id", "site_code", "tumor_type", "stage", "treatment_line",
    "baseline_clinical_key", "mr_internal_ref", "mr_sequence", "mask_internal_ref",
    "rnaseq_internal_ref", "rnaseq_platform", "rnaseq_normalization",
    "administered_regimen", "response_definition", "response_status", "followup_status",
)


def timing(row, field, allowed):
    try:
        return allowed(int(row[field]))
    except ValueError:
        return False


def audit(source, scope, response_labels, assessment_window):
    with TEMPLATE.open() as template:
        columns = next(csv.reader(template))
    with source.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != columns:
            raise ValueError("Use the cohort template with the exact header and no extra columns.")
        rows = []
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError("A row has the wrong number of CSV fields.")
            rows.append({key: value.strip() for key, value in row.items()})

    ids = Counter(row["research_case_id"] for row in rows)
    issues = Counter()
    usable = 0
    outcomes = [0, 0]
    for row in rows:
        missing = any(not row[field] for field in REQUIRED)
        checks = {
            "required_fields_missing": missing,
            "duplicate_case_id": bool(row["research_case_id"]) and ids[row["research_case_id"]] > 1,
            "outside_protocol_scope": any(row[field] != value for field, value in scope.items()),
            "mr_timing_invalid": not timing(row, "mr_day_relative_to_treatment", lambda day: day < 0),
            "rnaseq_timing_invalid": not timing(row, "rnaseq_day_relative_to_treatment", lambda day: day < 0),
            "mask_not_accepted": row["mask_review_status"] != "accepted",
            "response_label_invalid": row["response_status"] not in response_labels,
            "assessment_outside_window": not timing(
                row, "response_assessment_day", lambda day: assessment_window[0] <= day <= assessment_window[1]),
            "followup_incomplete": row["followup_status"] != "complete",
        }
        issues.update(key for key, invalid in checks.items() if invalid)
        if not any(checks.values()):
            usable += 1
            outcomes[response_labels.index(row["response_status"])] += 1
    return {
        "total_rows": len(rows),
        "rows_passing_metadata_checks": usable,
        "issue_counts": dict(sorted(issues.items())),
        "passing_positive_outcomes": outcomes[0],
        "passing_negative_outcomes": outcomes[1],
        "both_outcomes_present": all(outcomes),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    for name in ("tumor-type", "treatment-line", "administered-regimen", "response-definition"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--response-labels", nargs=2, metavar=("POSITIVE", "NEGATIVE"), required=True)
    parser.add_argument("--assessment-window", nargs=2, type=int, metavar=("START", "END"), required=True)
    args = parser.parse_args()
    scope = {key: getattr(args, key).strip() for key in
             ("tumor_type", "treatment_line", "administered_regimen", "response_definition")}
    labels = [value.strip() for value in args.response_labels]
    start, end = args.assessment_window
    if not all(scope.values()) or not all(labels) or labels[0] == labels[1] or not 0 < start <= end:
        parser.error("Provide a nonempty protocol scope, two distinct labels and a positive ordered window.")
    try:
        print(json.dumps(audit(args.source, scope, labels, args.assessment_window), indent=2))
    except (OSError, ValueError) as error:
        parser.exit(1, f"Cohort audit stopped: {error.strerror if isinstance(error, OSError) else error}\n")


if __name__ == "__main__":
    main()
