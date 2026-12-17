"""Exploratory MKI67-by-assignment interaction for BrighTNess arms B and C."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import chi2, norm

from audit_gse163882 import load_sample_metadata


def fit(design, y):
    def objective(beta):
        linear = design @ beta
        return np.sum(np.logaddexp(0, linear) - y * linear), design.T @ (expit(linear) - y)

    fit_result = minimize(objective, np.zeros(design.shape[1]), jac=True, method="BFGS",
                          options={"gtol": 1e-6})
    if not fit_result.success:
        raise ValueError(fit_result.message)
    probabilities = expit(design @ fit_result.x)
    covariance = np.linalg.inv(design.T @ (design * (probabilities * (1 - probabilities))[:, None]))
    return fit_result.x, covariance, fit_result.fun


def audit(metadata, expression):
    ids, fields = load_sample_metadata(metadata)
    if any(not sample.endswith("_RNAseq") for sample in ids):
        raise ValueError("Unexpected sample ID format")
    ids = [sample.removesuffix("_RNAseq") for sample in ids]
    with gzip.open(expression, "rt", newline="") as file:
        reader = csv.reader(file, delimiter="\t")
        _, *columns = next(reader)
        if len(set(columns)) != len(columns) or set(columns) != set(ids):
            raise ValueError("Expression and outcome IDs do not match one-to-one")
        rows = [row[1:] for row in reader if row and row[0] == "MKI67"]
    if len(rows) != 1 or len(rows[0]) != len(columns):
        raise ValueError("Expected exactly one complete MKI67 row")
    expression_by_id = dict(zip(columns, map(float, rows[0]), strict=True))
    assignment = np.asarray(fields["planned_arm_code"])
    outcomes = np.asarray(fields["pathologic_complete_response"])
    if set(assignment) != {"A", "B", "C"} or not set(outcomes) <= {"pCR", "RD"}:
        raise ValueError("Unexpected arm or response label")
    keep = np.isin(assignment, ["B", "C"])
    treatment = (assignment[keep] == "B").astype(float)
    y = (outcomes[keep] == "pCR").astype(float)
    marker = np.asarray([expression_by_id[sample] for sample in ids])[keep]
    if not np.isfinite(marker).all() or marker.std() == 0:
        raise ValueError("Nonfinite or constant marker")
    standardized = (marker - marker.mean()) / marker.std()
    reduced = np.column_stack([np.ones(len(y)), treatment, standardized])
    full = np.column_stack([reduced, treatment * standardized])
    _, _, reduced_loss = fit(reduced, y)
    coefficients, covariance, full_loss = fit(full, y)
    interaction = coefficients[-1]
    margin = norm.ppf(0.975) * np.sqrt(covariance[-1, -1])
    return dict(accession="GSE164458", gene="MKI67", contrast="B versus C",
                n=len(y), pcr=int(y.sum()), arm_n={arm: int((assignment == arm).sum()) for arm in ("B", "C")},
                expression_center=float(marker.mean()), expression_sd=float(marker.std()),
                interaction_odds_ratio_per_sd=float(np.exp(interaction)),
                wald_95pct=np.exp([interaction - margin, interaction + margin]).tolist(),
                likelihood_ratio_p=float(chi2.sf(2 * (reduced_loss - full_loss), 1)),
                source_sha256={role: hashlib.sha256(path.read_bytes()).hexdigest()
                               for role, path in (("metadata", metadata), ("expression", expression))})



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("expression", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.metadata, args.expression), indent=2))
