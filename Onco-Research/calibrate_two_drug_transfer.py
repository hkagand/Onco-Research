"""Estimate per-drug assay offsets from matched lines, then assess frozen predictions."""
import argparse
from pathlib import Path

import numpy as np

from benchmark_multidrug import ranking_metrics
from common_auc import records, write
from evaluate_two_drug_auc import MODELS, SEED, read_cohort
from prepare_two_drug_auc import DRUGS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--labels", type=Path)
    parser.add_argument("--drug-ids", nargs=2)
    parser.add_argument("--direct-predictions", type=Path)
    args = parser.parse_args()
    if bool(args.labels) != bool(args.drug_ids):
        parser.error("Custom calibration requires --labels and --drug-ids")
    drugs = tuple(args.drug_ids or DRUGS)
    source = args.source
    cohort = records(source / "cohort.csv")
    bridge = [r for r in cohort if r["status"] == "training_line"]
    test = [r for r in cohort if r["status"] == "external"]
    labels = args.labels or source
    _, gdsc = read_cohort(labels / "GDSC2_labels.csv", drugs)
    _, ctrp = read_cohort(labels / "CTRPv2_labels.csv", drugs)
    if args.labels:
        bridge = [r for r in records(source / "training.csv")
                  if r["model_id"] in gdsc and r["model_id"] in ctrp]
    if not bridge or not test or not all(r["donor_id"] for r in bridge + test):
        raise ValueError("Bridge and test require known donors and paired responses")
    if {r["donor_id"] for r in bridge} & {r["donor_id"] for r in test}:
        raise ValueError("Calibration and test donors overlap")

    # Give each bridge donor equal weight, even if it contributed multiple lines.
    bridge_ids = [r["model_id"] for r in bridge]
    bridge_groups = np.array([r["donor_id"] for r in bridge])
    deltas = np.array([np.subtract(ctrp[model], gdsc[model]) for model in bridge_ids])
    donors = np.unique(bridge_groups)
    donor_delta = np.stack([np.median(deltas[bridge_groups == donor], axis=0) for donor in donors])
    offset = np.median(donor_delta, axis=0)

    rows = records(source / "predictions.csv")
    indexed = {(r["model_id"], r["drug_id"]): r for r in rows}
    keys = [(r["model_id"], drug) for r in test for drug in drugs]
    assert len(rows) == len(indexed) == len(keys) and set(indexed) == set(keys)

    def matrix(column):
        return np.array([float(indexed[key][column]) for key in keys]).reshape(len(test), len(drugs))

    observed = matrix("observed_auc")
    expected = np.sign(observed[:, 0] - observed[:, 1])
    keep = expected != 0
    groups, indices = np.unique([r["donor_id"] for r in test], return_inverse=True)
    rng = np.random.default_rng(SEED)
    n = len(groups)
    weights = rng.multinomial(n, np.full(n, 1 / n), size=10000)

    def accuracy_scores(pred):
        order = np.sign(pred[:, 0] - pred[:, 1])
        return (order == expected) + .5 * (order == 0)

    def interval(values, valid):
        numerator = np.bincount(indices, weights=values * valid, minlength=n)
        denominator = np.bincount(indices, weights=valid, minlength=n)
        counts = weights @ denominator
        values = (weights @ numerator)[counts > 0] / counts[counts > 0]
        return (numerator.sum() / denominator.sum(), *np.percentile(values, [2.5, 97.5]))

    calibrated = {name: matrix(name) + offset for name in MODELS}
    metrics, comparisons = [], []
    for name in MODELS:
        raw = matrix(name)
        for method, predictions in (("raw", raw), ("offset", calibrated[name])):
            metrics.append(dict(model=name, method=method, lines=len(test), donors=n,
                                **ranking_metrics(observed, predictions)))
        for reference, pred in (("same_model_raw", raw),
                                ("offset_drug_mean", calibrated["drug_mean"])):
            if name == "drug_mean" and reference == "offset_drug_mean":
                continue
            for metric, diffs, valid in (
                ("mae", (np.abs(calibrated[name] - observed) - np.abs(pred - observed)).mean(axis=1),
                 np.ones(len(test), dtype=bool)),
                ("pairwise_accuracy", accuracy_scores(calibrated[name]) - accuracy_scores(pred), keep),
            ):
                delta, lower, upper = interval(diffs, valid)
                comparisons.append(dict(model=name, reference=reference, metric=metric,
                                        delta=delta, lower95=lower, upper95=upper))
    parameters = [dict(drug_id=drug, bridge_lines=len(bridge), bridge_donors=len(donors),
                       offset=value, lower_quartile=np.percentile(donor_delta[:, i], 25),
                       upper_quartile=np.percentile(donor_delta[:, i], 75))
                  for i, (drug, value) in enumerate(zip(drugs, offset))]
    predictions = [dict(indexed[key], **{name + "_offset": values.flat[i]
                                         for name, values in calibrated.items()})
                   for i, key in enumerate(keys)]
    args.output.mkdir()
    if args.labels:
        bridge_rows = [dict(row, **{f"delta_{drug}": deltas[i, j] for j, drug in enumerate(drugs)})
                       for i, row in enumerate(bridge)]
        write(args.output / "bridge.csv", bridge_rows, list(bridge_rows[0]))
    if args.direct_predictions:
        from evaluate_direct_auc_difference import DRUGS as direct_drugs, summarize

        if drugs != direct_drugs:
            raise ValueError("Direct predictions must use the same ordered drug IDs")
        by_model = {r["model_id"]: r for r in records(args.direct_predictions)}
        order = [by_model[r["model_id"]] for r in test]
        observed_difference = observed[:, 0] - observed[:, 1]
        direct_observed = np.array([float(r["observed_contrast"]) for r in order])
        if len(by_model) != len(test) or not np.allclose(observed_difference, direct_observed, rtol=0, atol=1e-12):
            raise ValueError("Direct predictions do not match external labels")
        shift = offset[0] - offset[1]
        names = ("drug_mean", "ridge_separate", "mlp_separate", "ridge_direct", "mlp_direct")
        contrasts = {name: np.array([float(r[name]) for r in order]) + shift for name in names}
        contrast_metrics, contrast_comparisons = summarize(observed_difference, contrasts)
        write(args.output / "calibrated_contrast_metrics.csv", contrast_metrics, list(contrast_metrics[0]))
        write(args.output / "calibrated_contrast_comparisons.csv", contrast_comparisons,
              list(contrast_comparisons[0]))
    for name, result in (("parameters", parameters), ("metrics", metrics),
                         ("comparisons", comparisons), ("predictions", predictions)):
        write(args.output / f"{name}.csv", result, list(result[0]))


if __name__ == "__main__":
    main()
