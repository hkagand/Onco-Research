"""Measure paired drug discrimination on frozen CTRPv2 predictions."""
import argparse
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

from common_auc import records, write
from evaluate_two_drug_auc import MODELS, SEED
from prepare_two_drug_auc import DRUGS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("predictions", type=Path)
    parser.add_argument("cohort", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--drug-ids", nargs=2)
    parser.add_argument("--raw", action="store_true")
    parser.add_argument("--new-donors", type=Path,
                        help="External subgroup CSV containing previous_pair_donor flags")
    args = parser.parse_args()
    drugs = args.drug_ids or DRUGS
    rows = records(args.predictions)
    test = [row for row in records(args.cohort) if row["status"] == "external"]
    if args.new_donors:
        selected = {row["model_id"] for row in records(args.new_donors)
                    if row["previous_pair_donor"] == "0"}
        rows = [row for row in rows if row["model_id"] in selected]
        test = [row for row in test if row["model_id"] in selected]
    indexed = {(row["model_id"], row["drug_id"]): row for row in rows}
    keys = [(row["model_id"], drug) for row in test for drug in drugs]
    if len(rows) != len(indexed) or len(keys) != len(indexed) or set(keys) != set(indexed):
        raise ValueError("Predictions and external cohort disagree")

    def contrast(column):
        auc = np.array([float(indexed[key][column]) for key in keys]).reshape(len(test), 2)
        return auc[:, 0] - auc[:, 1]

    observed = contrast("observed_auc")
    valid = observed != 0
    positive = observed[valid] > 0
    donors, index = np.unique([row["donor_id"] for row, ok in zip(test, valid) if ok],
                              return_inverse=True)
    n = len(donors)
    weights = np.random.default_rng(SEED).multinomial(n, np.full(n, 1 / n), size=10000)
    weights = np.vstack((np.ones(n), weights))
    npos, nneg = weights[:, index[positive]].sum(axis=1), weights[:, index[~positive]].sum(axis=1)
    evaluable = (npos > 0) & (nneg > 0)
    weights, npos, nneg = weights[evaluable], npos[evaluable], nneg[evaluable]

    def counts(values):
        return weights @ np.bincount(index, weights=values, minlength=n)

    results = []
    for name in MODELS:
        raw = contrast(name)[valid]
        score = raw if args.raw else contrast(name + "_offset")[valid]
        # A constant offset preserves ordering, unless roundoff breaks a tie.
        if not np.allclose(score - raw, (score - raw)[0], atol=1e-12, rtol=0):
            raise ValueError("Calibration is not a constant contrast shift")
        tp_rate = counts(positive & (score > 0)) / npos
        tn_rate = counts(~positive & (score < 0)) / nneg
        # Use the raw score for AUROC to avoid rounding artifacts from the offset.
        diff = raw[positive, None] - raw[None, ~positive]
        pair = (diff > 0) + 0.5 * (diff == 0)
        wp, wn = weights[:, index[positive]], weights[:, index[~positive]]
        auc = ((wp @ pair) * wn).sum(axis=1) / (npos * nneg)
        assert np.isclose(auc[0], roc_auc_score(positive, raw))
        positive_name = "second_drug_recall" if args.drug_ids else "sn38_recall"
        negative_name = "first_drug_recall" if args.drug_ids else "paclitaxel_recall"
        positive_count = "second_drug_lines" if args.drug_ids else "sn38_lines"
        negative_count = "first_drug_lines" if args.drug_ids else "paclitaxel_lines"
        for metric, values in (("auroc", auc), ("balanced_accuracy", (tp_rate + tn_rate) / 2),
                               (positive_name, tp_rate), (negative_name, tn_rate)):
            low, high = np.percentile(values[1:], [2.5, 97.5])
            results.append(dict(model=name, metric=metric, value=values[0], lower95=low, upper95=high,
                                **{positive_count: int(positive.sum()), negative_count: int((~positive).sum())},
                                donors=n, bootstrap_draws=len(values) - 1, seed=SEED))

    args.output.mkdir()
    write(args.output / "metrics.csv", results, list(results[0]))


if __name__ == "__main__":
    main()
