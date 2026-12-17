"""Cross-fit a prior expression signature for randomized assignment contrasts."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.model_selection import StratifiedKFold

from audit_gse163882 import load_sample_metadata

# Prespecified after checking gene availability and before computing outcomes.
ABSENT = {"MGC12916", "GSG2"}


def signature_matrix(expression, ids, genes):
    with gzip.open(expression, "rt", newline="") as file:
        reader = csv.reader(file, delimiter="\t")
        _, *columns = next(reader)
        if set(columns) != set(ids) or len(set(columns)) != len(columns):
            raise ValueError("Expression sample IDs do not match")
        positions = {sample: index for index, sample in enumerate(columns)}
        values = {}
        for gene, *row in reader:
            if gene in genes:
                if gene in values or len(row) != len(columns):
                    raise ValueError("Duplicate or malformed signature gene")
                values[gene] = [float(row[positions[sample]]) for sample in ids]
    if genes - values.keys() != ABSENT or not np.isfinite(list(values.values())).all():
        raise ValueError("Unexpected missing or nonfinite expression")
    return values


def load_trial(metadata, expression, frozen_path):
    frozen = json.loads(frozen_path.read_text())["models"]["clinical_plus_rnaseq"]
    symbols = frozen["symbols"]
    if len(set(symbols)) != len(symbols):
        raise ValueError("Duplicate frozen gene symbols")
    weights = dict(zip(symbols, frozen["coefficients"][-len(symbols):], strict=True))
    ids, fields = load_sample_metadata(metadata)
    if any(not sample.endswith("_RNAseq") for sample in ids):
        raise ValueError("Unexpected GEO sample identifiers")
    values = signature_matrix(expression, [i.removesuffix("_RNAseq") for i in ids], set(symbols))
    genes = [gene for gene in symbols if gene in values]
    arms = np.asarray(fields["planned_arm_code"])
    outcome = np.asarray(fields["pathologic_complete_response"])
    if set(arms) != {"A", "B", "C"} or set(outcome) != {"pCR", "RD"}:
        raise ValueError("Unexpected arm or outcome")
    keep = np.isin(arms, ["B", "C"])
    x = np.column_stack([values[gene] for gene in genes])[keep]
    treatment = (arms[keep] == "B").astype(int)
    y = (outcome[keep] == "pCR").astype(int)
    return x, treatment, y, np.asarray([weights[gene] for gene in genes])


def standardized_score(x, train, weights):
    mean, scale = x[train].mean(axis=0), x[train].std(axis=0)
    if np.any(scale == 0):
        raise ValueError("Zero gene variance in training fold")
    score = ((x - mean) / scale) @ weights
    return (score - score[train].mean()) / score[train].std()


def compare(metadata, expression, frozen_path):
    x, treatment, y, weights = load_trial(metadata, expression, frozen_path)
    # Conditional allocation probability for B versus C is 1/2.
    target = 2 * (2 * treatment - 1) * (y - 0.5)
    strata = 2 * treatment + y
    splitter = StratifiedKFold(5, shuffle=True, random_state=164458)
    constant, signature = np.zeros(len(y)), np.zeros(len(y))
    folds = []
    for train, test in splitter.split(x, strata):
        score = standardized_score(x, train, weights)
        design = np.column_stack([np.ones(len(y)), score])
        coefficients = np.linalg.lstsq(design[train], target[train], rcond=None)[0]
        signature[test] = np.clip(design[test] @ coefficients, -1, 1)
        constant[test] = target[train].mean()
        loss_constant = np.mean((target[test] - constant[test]) ** 2)
        loss_signature = np.mean((target[test] - signature[test]) ** 2)
        folds.append(dict(n=len(test), constant_mse=float(loss_constant),
                          signature_mse=float(loss_signature), interaction_slope=float(coefficients[1])))
    baseline_mse = float(np.mean((target - constant) ** 2))
    signature_mse = float(np.mean((target - signature) ** 2))
    return dict(accession="GSE164458", n=len(y), contrast="B versus C",
                included_genes=x.shape[1], absent_genes=sorted(ABSENT),
                constant_mse=baseline_mse, signature_mse=signature_mse,
                delta_mse=signature_mse - baseline_mse, folds=folds,
                source_sha256={role: hashlib.sha256(path.read_bytes()).hexdigest()
                               for role, path in (("metadata", metadata), ("expression", expression),
                                                  ("signature", frozen_path))})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("metadata", "expression", "frozen"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.metadata, args.expression, args.frozen), indent=2))
