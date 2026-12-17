"""Evaluate the frozen 48-gene score in an authorized randomized trial."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import NormalDist

import numpy as np

from audit_external_trial_manifest import audit

from benchmark_brightness_signature import ABSENT
FROZEN = Path(__file__).with_name("gse163882_frozen.json")


def evaluate(manifest, expression, trial):
    readiness = audit(manifest, trial)
    if readiness["total_rows"] == 0 or readiness["issue_counts"]:
        return {"status": "blocked_by_manifest", "readiness": readiness}

    with manifest.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    weights = json.loads(FROZEN.read_text())["models"]["clinical_plus_rnaseq"]
    included = [symbol for symbol in weights["symbols"] if symbol not in ABSENT]
    coefficients = dict(zip(weights["symbols"], weights["coefficients"][-len(weights["symbols"]):], strict=True))
    with expression.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        header = reader.fieldnames or []
        if len(header) != len(set(header)) or set(header) != {"rnaseq_sample_code", *included}:
            raise ValueError("Expression CSV must contain exactly the frozen 48 symbols and the RNA sample code.")
        by_sample = {}
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError("Malformed expression row.")
            sample = row["rnaseq_sample_code"].strip()
            if not sample or sample in by_sample:
                raise ValueError("Missing or duplicated RNA sample code.")
            try:
                by_sample[sample] = [float(row[symbol]) for symbol in included]
            except ValueError:
                raise ValueError("Expression values must be numeric.") from None
    codes = [row["rnaseq_sample_code"].strip() for row in rows]
    if set(codes) != set(by_sample):
        raise ValueError("Expression and manifest sample codes must match one-to-one.")
    matrix = np.asarray([by_sample[code] for code in codes])
    if not np.isfinite(matrix).all() or np.any(matrix.std(axis=0) == 0):
        raise ValueError("Nonfinite expression or zero gene variance.")
    score = ((matrix - matrix.mean(axis=0)) / matrix.std(axis=0)) @ np.asarray(
        [coefficients[symbol] for symbol in included])
    if score.std() <= np.finfo(float).eps:
        raise ValueError("The weighted score has no variation.")
    score = (score - score.mean()) / score.std()
    assignment = np.asarray([int(row["carboplatin_assigned"]) for row in rows])
    response = np.asarray([int(row["pcr"]) for row in rows])
    bev = np.asarray([row["bevacizumab_assigned"].strip() for row in rows])
    masks = ({"no_randomized_bevacizumab": bev == "0", "randomized_bevacizumab": bev == "1"}
             if trial == "calgb40603" else {"all": np.ones(len(rows), dtype=bool)})
    return dict(status="evaluated", trial=trial, n=len(rows), genes=len(included),
                frozen_sha256=hashlib.sha256(FROZEN.read_bytes()).hexdigest(),
                strata={name: interaction(score[mask], assignment[mask], response[mask])
                        for name, mask in masks.items()})


def interaction(score, arm, y):
    arm_n = [int(np.sum(arm == code)) for code in (0, 1)]
    result = dict(control_n=arm_n[0], carboplatin_n=arm_n[1])
    design = np.column_stack([np.ones(len(y)), arm, score, arm * score])
    if min(arm_n) < 3 or np.linalg.matrix_rank(design) < 4 or len(np.unique(y)) < 2:
        return dict(result, status="not_estimable")
    beta, *_ = np.linalg.lstsq(design, y, rcond=None)
    inverse = np.linalg.pinv(design)
    leverage = np.sum(design * inverse.T, axis=1)
    if np.any(1 - leverage < 1e-8):
        return dict(result, status="not_estimable")
    residual = (y - design @ beta) / (1 - leverage)
    se = float(np.linalg.norm(inverse[-1] * residual))
    if not np.isfinite(se) or se <= np.finfo(float).eps:
        return dict(result, status="not_estimable")
    margin = NormalDist().inv_cdf(0.975) * se
    return dict(result, status="estimated", interaction_risk_difference=float(beta[-1]),
                standard_error_hc3=se, interval_95pct=[float(beta[-1] - margin), float(beta[-1] + margin)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("expression", type=Path)
    parser.add_argument("--trial", required=True, choices=("calgb40603", "geparsixto"))
    args = parser.parse_args()
    try:
        print(json.dumps(evaluate(args.manifest, args.expression, args.trial), indent=2))
    except ValueError as error:
        parser.exit(1, f"External analysis stopped: {error}\n")
