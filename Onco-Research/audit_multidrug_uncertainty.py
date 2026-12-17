"""Paired donor bootstrap of differences on fixed cross-validation predictions."""
import itertools
from pathlib import Path

import numpy as np

from benchmark_multidrug import DRUGS, read_rows, write_rows

ROOT = Path(__file__).resolve().parent
MODELS = ("drug_mean", "ridge", "mlp")
SEED = 6073
DRAWS = 10000


def main():
    predictions = read_rows(ROOT / "multidrug_benchmark/predictions.csv")
    allocation = {(int(row["repeat_id"]), row["model_id"]): row
                  for row in read_rows(ROOT / "validation/predictions.csv")}
    records = {(int(row["repeat"]), row["model_id"], row["drug_id"]): row for row in predictions}
    assert len(records) == len(predictions)
    repeats = sorted({key[0] for key in records})
    ids = sorted({key[1] for key in records})
    assert len(records) == len(repeats) * len(ids) * len(DRUGS)
    donors = {model: allocation[repeats[0], model]["group_id"] for model in ids}
    for repeat, model, drug in records:
        group = allocation[repeat, model]
        assert group["group_id"] == donors[model] and group["fold"] == records[repeat, model, drug]["fold"]
    groups = sorted(set(donors.values()))
    index = [groups.index(donors[model]) for model in ids]

    def matrix(repeat, column):
        return np.array([[float(records[repeat, model, drug][column]) for drug in DRUGS]
                         for model in ids])

    def by_donor(values):
        return np.bincount(index, weights=values, minlength=len(groups))

    rng = np.random.default_rng(SEED)
    weights = np.vstack((np.ones(len(groups)), rng.multinomial(
        len(groups), np.full(len(groups), 1 / len(groups)), size=DRAWS)))
    scores = {model: [] for model in MODELS}
    for repeat in repeats:
        y = matrix(repeat, "observed_auc")
        i, j = zip(*itertools.combinations(range(len(DRUGS)), 2))
        observed = np.sign(y[:, i] - y[:, j])
        comparable = observed != 0
        pair_count = weights @ by_donor(comparable.sum(axis=1))
        count = weights @ by_donor(np.ones(len(ids)))
        for model in MODELS:
            estimate = matrix(repeat, model)
            predicted = np.sign(estimate[:, i] - estimate[:, j])
            pair = ((observed == predicted) + .5 * (predicted == 0)) * comparable
            top = np.argmin(estimate, axis=1)
            hit = y[np.arange(len(y)), top] == y.min(axis=1)
            scores[model].append(np.column_stack((
                (weights @ by_donor(np.abs(estimate - y).mean(axis=1))) / count,
                (weights @ by_donor(pair.sum(axis=1))) / pair_count,
                (weights @ by_donor(hit)) / count,
            )))
    scores = {model: np.mean(values, axis=0) for model, values in scores.items()}
    checks = {row["model"]:row for row in read_rows(ROOT / "multidrug_benchmark/summary.csv")}
    metrics = ("mae", "pairwise_accuracy", "top1_accuracy")
    for model in MODELS:
        assert np.allclose(scores[model][0], [float(checks[model][key]) for key in metrics], atol=1e-12)
    results = []
    for model in MODELS[1:]:
        delta = scores[model] - scores["drug_mean"]
        for k, metric in enumerate(metrics):
            low, high = np.percentile(delta[1:, k], [2.5, 97.5])
            results.append(dict(model=model, reference="drug_mean", metric=metric,
                                difference=delta[0, k], lower95=low, upper95=high,
                                lines=len(ids), donor_groups=len(groups), repeats=len(repeats),
                                bootstrap_draws=DRAWS, seed=SEED))
    write_rows(ROOT / "multidrug_benchmark/paired_uncertainty.csv", results)


if __name__ == "__main__":
    main()
