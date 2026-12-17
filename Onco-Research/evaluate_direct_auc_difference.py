"""Fit the paired AUC difference on GDSC2 and compare frozen CTRPv2 predictions."""
import argparse
import csv
from pathlib import Path

import joblib
import numpy as np
from sklearn.model_selection import GroupKFold

from benchmark_multidrug import GRID, estimator
from benchmark_trees import load_expression
from common_auc import records, write
from evaluate_two_drug_auc import SEED, fit_panel

DRUGS = ("1022", "1026")


def summarize(observed, predictions):
    positive, negative = observed > 0, observed < 0
    if not positive.any() or not negative.any():
        raise ValueError("Two observed ranking directions are required")
    n = len(observed)
    weights = np.random.default_rng(SEED).multinomial(n, np.full(n, 1 / n), size=10000)
    weights = np.vstack((np.ones(n), weights))
    wp, wn = weights[:, positive], weights[:, negative]
    np_count, nn_count = wp.sum(1), wn.sum(1)
    included = (np_count > 0) & (nn_count > 0)
    metrics, draws = [], {}
    for name, estimate in predictions.items():
        differences = estimate[positive, None] - estimate[None, negative]
        ranks = (differences > 0) + .5 * (differences == 0)
        auc = ((wp[included] @ ranks) * wn[included]).sum(1) / (np_count[included] * nn_count[included])
        recall_a = (wn[included] @ (estimate[negative] < 0)) / nn_count[included]
        recall_b = (wp[included] @ (estimate[positive] > 0)) / np_count[included]
        mae = (weights[included] @ np.abs(estimate - observed)) / n
        metrics_by_name = dict(auroc=auc, balanced_accuracy=(recall_a + recall_b) / 2,
                               tanespimycin_recall=recall_b, azd7762_recall=recall_a, contrast_mae=mae)
        draws[name] = metrics_by_name
        for metric, values in metrics_by_name.items():
            low, high = np.percentile(values[1:], [2.5, 97.5])
            metrics.append(dict(model=name, metric=metric, value=values[0], lower95=low, upper95=high,
                                donors=n, bootstrap_draws=len(values)-1))
    comparisons = []
    for model, reference in (("ridge_direct", "ridge_separate"), ("mlp_direct", "mlp_separate"),
                             ("ridge_direct", "drug_mean"), ("mlp_direct", "drug_mean")):
        for metric in ("auroc", "balanced_accuracy", "contrast_mae"):
            delta = draws[model][metric] - draws[reference][metric]
            low, high = np.percentile(delta[1:], [2.5, 97.5])
            comparisons.append(dict(model=model, reference=reference, metric=metric,
                                    delta=delta[0], lower95=low, upper95=high))
    return metrics, comparisons


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("paired_labels", "prior_model", "expression", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    train = records(args.prior_model / "training.csv")
    test = records(args.prior_model / "cohort.csv")
    if {r["donor_id"] for r in train} & {r["donor_id"] for r in test}:
        raise ValueError("Donor overlap")
    train_ids, test_ids = ([r["model_id"] for r in cohort] for cohort in (train, test))
    assert len(train_ids) == len({r["donor_id"] for r in train})
    assert len(test_ids) == len({r["donor_id"] for r in test})
    gdsc = {r["model_id"]: float(r["auc_anchor"]) - float(r["auc_alternative"])
            for r in records(args.paired_labels)
            if r["alternative"] == "Tanespimycin" and r["scope"] == "GDSC2_training"}
    if set(gdsc) != set(train_ids):
        raise ValueError("Training IDs differ from prior evaluation")
    expr = load_expression(args.expression, set(train_ids + test_ids))
    x, xt = (np.stack([expr[model] for model in ids]) for ids in (train_ids, test_ids))
    y = np.array([gdsc[model] for model in train_ids])
    folds = list(GroupKFold(n_splits=5).split(x, groups=[r["donor_id"] for r in train]))
    genes, scaler = fit_panel(x)
    tuned, models, direct = [], {}, {}
    for name, settings in GRID.items():
        losses = []
        for fit, val in folds:
            keep, fold_scaler = fit_panel(x[fit])
            a = fold_scaler.transform(x[fit][:, keep])
            b = fold_scaler.transform(x[val][:, keep])
            losses.append([np.abs(estimator(name, setting, len(fit), SEED).fit(a, y[fit])
                                  .predict(b) - y[val]).mean() for setting in settings])
        means = np.mean(losses, axis=0)
        winner = int(np.argmin(means))
        tuned.extend(dict(model=name, setting=str(setting), cv_contrast_mae=means[k], selected=int(k == winner))
                     for k, setting in enumerate(settings))
        models[name] = estimator(name, settings[winner], len(x), SEED).fit(scaler.transform(x[:, genes]), y)
        direct[name + "_direct"] = models[name].predict(scaler.transform(xt[:, genes]))

    # Read external responses and old scores only after fitting the models.
    rows = records(args.prior_model / "predictions.csv")
    indexed = {(r["model_id"], r["drug_id"]): r for r in rows}
    assert len(indexed) == len(rows) == len(test_ids) * len(DRUGS)

    def contrast(column):
        return np.array([float(indexed[model, DRUGS[0]][column]) - float(indexed[model, DRUGS[1]][column])
                         for model in test_ids])

    observed = contrast("observed_auc")
    predictions = dict(drug_mean=contrast("drug_mean"), ridge_separate=contrast("ridge"),
                       mlp_separate=contrast("mlp"), **direct)
    metrics, comparisons = summarize(observed, predictions)
    results = [dict(model_id=model, observed_contrast=observed[i],
                    **{key: value[i] for key, value in predictions.items()}) for i, model in enumerate(test_ids)]
    args.output.mkdir()
    with args.expression.open(newline="") as file:
        header = next(csv.reader(file))
    joblib.dump(dict(genes=[header[i+1] for i in genes], scaler=scaler, models=models, drug_order=DRUGS),
                args.output / "frozen_models.joblib")
    for name, values in (("metrics", metrics), ("comparisons", comparisons), ("tuning", tuned),
                         ("predictions", results)):
        write(args.output / f"{name}.csv", values, list(values[0]))


if __name__ == "__main__":
    main()
