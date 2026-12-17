"""Evaluate four-drug in-vitro rankings without reusing test donors."""
import argparse
import itertools
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr
from sklearn.compose import TransformedTargetRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupShuffleSplit
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler

from benchmark_trees import load_expression, panel, read_rows, write_rows

DRUGS = ("1080", "1494", "1811", "1817")
GRID = {"ridge": (.1, 1, 10), "mlp": ((1, 40), (1, 80), (10, 40), (10, 80))}


def estimator(name, setting, count, seed):
    if name == "ridge":
        return Ridge(alpha=count * setting)
    alpha, epochs = setting
    return TransformedTargetRegressor(
        regressor=MLPRegressor(hidden_layer_sizes=(32, 16, 8), activation="relu",
                               solver="adam", max_iter=epochs, alpha=alpha, batch_size=32,
                               n_iter_no_change=epochs, random_state=seed),
        transformer=StandardScaler(),
    )


def ranking_metrics(y, estimate):
    i, j = zip(*itertools.combinations(range(y.shape[1]), 2))
    observed_order = np.sign(y[:, i] - y[:, j])
    estimated_order = np.sign(estimate[:, i] - estimate[:, j])
    comparable = observed_order != 0
    pair_scores = (observed_order == estimated_order) + .5 * (estimated_order == 0)
    top = np.argmin(estimate, axis=1)
    hit = y[np.arange(len(y)), top] == y.min(axis=1)
    within = [spearmanr(y[:, k], estimate[:, k]).statistic
              if np.ptp(estimate[:, k]) > 0 else np.nan for k in range(y.shape[1])]
    return dict(mae=np.mean(np.abs(y - estimate)),
                pairwise_accuracy=np.mean(pair_scores[comparable]),
                top1_accuracy=np.mean(hit),
                mean_per_drug_spearman=np.mean(within))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("expression", "labels", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    doses = {}
    for row in read_rows(args.labels):
        key = row["model_id"], row["drug_id"]
        if key in doses:
            raise ValueError(f"Repeated label: {key}")
        doses[key] = float(row["auc"])
    ids = sorted({model for model, _ in doses
                  if all((model, drug) in doses for drug in DRUGS)})
    if len(ids) < 100:
        raise ValueError("Fewer than 100 complete four-drug profiles")
    values = load_expression(args.expression, set(ids))
    x = np.stack([values[model] for model in ids])
    y = np.array([[doses[model, drug] for drug in DRUGS] for model in ids])
    folds = read_rows(Path(__file__).resolve().parent / "validation/predictions.csv")
    metrics, tuning, predictions = [], [], []
    for repeat in (1, 2, 3):
        allocation = {r["model_id"]: r for r in folds if int(r["repeat_id"]) == repeat}
        group = np.array([allocation[model]["group_id"] for model in ids])
        outer = np.array([int(allocation[model]["fold"]) for model in ids])
        pred = {name: np.full_like(y, np.nan) for name in ("drug_mean", "ridge", "mlp")}
        for fold in range(1, 6):
            train, test = np.flatnonzero(outer != fold), np.flatnonzero(outer == fold)
            if set(group[train]) & set(group[test]):
                raise ValueError("Donor overlap")
            seed = 3100 + 10 * repeat + fold
            inner = GroupShuffleSplit(n_splits=1, test_size=.2, random_state=seed)
            ti, vi = next(inner.split(train, groups=group[train]))
            fit, val = train[ti], train[vi]
            xfit, xval = panel(x, fit, val)
            xtrain, xtest = panel(x, train, test)
            pred["drug_mean"][test] = y[train].mean(axis=0)
            for name, options in GRID.items():
                losses = [np.mean(np.abs(estimator(name, option, len(fit), seed)
                                         .fit(xfit, y[fit]).predict(xval) - y[val]))
                          for option in options]
                index = int(np.argmin(losses))
                setting = options[index]
                pred[name][test] = estimator(name, setting, len(train), seed).fit(
                    xtrain, y[train]).predict(xtest)
                tuning.append(dict(repeat=repeat, fold=fold, model=name,
                                   setting=setting, inner_mae=losses[index]))
        for name, estimate in pred.items():
            if not np.isfinite(estimate).all():
                raise ValueError("Missing outer predictions")
            scores = ranking_metrics(y, estimate)
            if name == "drug_mean":
                scores["mean_per_drug_spearman"] = np.nan
            metrics.append(dict(repeat=repeat, model=name, n=len(ids), **scores))
        for i, model in enumerate(ids):
            for j, drug in enumerate(DRUGS):
                predictions.append(dict(repeat=repeat, fold=outer[i], model_id=model,
                                        drug_id=drug, observed_auc=y[i, j],
                                        **{name: p[i, j] for name, p in pred.items()}))
        print(f"Repeat {repeat}: {len(ids)} complete four-drug test profiles", flush=True)
    keys = ("mae", "pairwise_accuracy", "top1_accuracy", "mean_per_drug_spearman")
    summary = [
        dict(model=name, n=len(ids),
             **{key: np.mean([r[key] for r in metrics if r["model"] == name]) for key in keys})
        for name in ("drug_mean", "ridge", "mlp")]
    args.output.mkdir()
    for name, data in (("summary", summary), ("repeated_metrics", metrics),
                       ("tuning", tuning), ("predictions", predictions)):
        write_rows(args.output / f"{name}.csv", data)
    print(summary)


if __name__ == "__main__":
    main()
