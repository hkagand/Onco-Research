"""Fit on GDSC2 only and evaluate a paired drug comparison in CTRPv2."""
import argparse
import csv
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

from benchmark_multidrug import GRID, estimator, ranking_metrics
from benchmark_trees import load_expression
from common_auc import records, write
from prepare_two_drug_auc import DRUGS

MODELS = ("drug_mean", "ridge", "mlp")
SEED = 6073


def fit_panel(x):
    variances = np.var(x, axis=0)
    genes = np.argsort(-variances, kind="stable")[:256]
    genes = genes[variances[genes] > 0]
    return genes, StandardScaler().fit(x[:, genes])


def read_cohort(path, drugs=DRUGS):
    rows = records(path)
    targets = {(row["model_id"], row["drug_id"]): float(row["auc"]) for row in rows}
    if len(rows) != len(targets):
        raise ValueError("Duplicate AUC labels")
    ids = sorted({model for model, _ in targets if all((model, drug) in targets for drug in drugs)})
    return ids, {model: [targets[model, drug] for drug in drugs] for model in ids}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("labels", "expression", "metadata", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--paired-labels", type=Path)
    parser.add_argument("--pair-names", nargs=2)
    parser.add_argument("--drug-ids", nargs=2)
    args = parser.parse_args()
    if any((args.paired_labels, args.pair_names, args.drug_ids)) and not all(
        (args.paired_labels, args.pair_names, args.drug_ids)
    ):
        parser.error("Pair mode requires --paired-labels, --pair-names and --drug-ids")
    drugs = tuple(args.drug_ids or DRUGS)
    args.output.mkdir()
    patient = {row["ModelID"]: row["PatientID"].strip() for row in records(args.metadata)}
    if args.paired_labels:
        anchor, alternative = args.pair_names
        pairs = [r for r in records(args.paired_labels) if r["alternative"] == alternative]
        train_rows = [r for r in pairs if r["scope"] == "GDSC2_training"]
        test_rows = [r for r in pairs if r["scope"] == "CTRPv2_outside_training"]
        novel = {r["model_id"] for r in pairs if r["scope"] == "CTRPv2_outside_all_previous"}
        for cohort in (train_rows, test_rows):
            if len({r["donor_id"] for r in cohort}) != len(cohort) or any(
                patient[r["model_id"]] != r["donor_id"] for r in cohort
            ):
                raise ValueError("Paired data must contain one line per verified donor")
        gdsc, ctrp = ({r["model_id"]: [float(r["auc_anchor"]), float(r["auc_alternative"])]
                       for r in cohort} for cohort in (train_rows, test_rows))
        train, test = sorted(gdsc), sorted(ctrp)
        training_donors = {patient[model] for model in train}
        audit = [(model, patient[model], "external") for model in test]
        write(args.output / "external_subgroups.csv",
              [dict(model_id=model, previous_pair_donor=int(model not in novel)) for model in test],
              ("model_id", "previous_pair_donor"))
    else:
        anchor, alternative = "paclitaxel", "sn38"
        train_candidates, gdsc = read_cohort(args.labels / "GDSC2_labels.csv")
        test_candidates, ctrp = read_cohort(args.labels / "CTRPv2_labels.csv")
        train = [model for model in train_candidates if patient[model]]
        training_donors = {patient[model] for model in train}
        audit = [(model, patient[model],
                  "missing_donor" if not patient[model] else
                  "training_line" if model in gdsc else
                  "training_donor" if patient[model] in training_donors else "external")
                 for model in test_candidates]
        test = [model for model, _, status in audit if status == "external"]
    if not train or not test or set(train) & set(test) or training_donors & {patient[m] for m in test}:
        raise ValueError("Invalid external cohort")
    fields = ("model_id", "donor_id", "status")
    write(args.output / "cohort.csv", [dict(zip(fields, row)) for row in audit], fields)
    write(args.output / "training.csv", [dict(model_id=model, donor_id=patient[model]) for model in train],
          ("model_id", "donor_id"))

    def lower_auc(values):
        order = np.sign(values[0] - values[1])
        return {-1: anchor, 1: alternative, 0: "tie"}[order]

    shared = [model for model, _, status in audit if status == "training_line"]
    switches = Counter((lower_auc(gdsc[model]), lower_auc(ctrp[model])) for model in shared)
    write(args.output / "shared_line_diagnostic.csv",
          [dict(gdsc2=gdsc_order, ctrpv2=ctrp_order, lines=count)
           for (gdsc_order, ctrp_order), count in sorted(switches.items())],
          ("gdsc2", "ctrpv2", "lines"))

    expr = load_expression(args.expression, set(train + test))
    x = np.stack([expr[model] for model in train])
    xt = np.stack([expr[model] for model in test])
    y = np.array([gdsc[model] for model in train])
    groups = np.array([patient[model] for model in train])
    splits = list(GroupKFold(n_splits=5).split(x, groups=groups))
    cv = []
    selected = {}
    genes, scaler = fit_panel(x)
    xfit, xexternal = scaler.transform(x[:, genes]), scaler.transform(xt[:, genes])
    predictions = {"drug_mean": np.broadcast_to(y.mean(axis=0), (len(test), len(drugs)))}
    models = {}
    for name, options in GRID.items():
        losses = []
        for fit, val in splits:
            fold_genes, fold_scaler = fit_panel(x[fit])
            a, b = [fold_scaler.transform(z[:, fold_genes]) for z in (x[fit], x[val])]
            losses.append([np.mean(np.abs(estimator(name, option, len(fit), SEED)
                                          .fit(a, y[fit]).predict(b) - y[val])) for option in options])
        mean_loss = np.mean(losses, axis=0)
        winner = int(np.argmin(mean_loss))
        for k, option in enumerate(options):
            cv.append(dict(model=name, setting=str(option), cv_mae=mean_loss[k], selected=int(k == winner)))
        selected[name] = options[winner]
        models[name] = estimator(name, selected[name], len(train), SEED).fit(xfit, y)
        predictions[name] = models[name].predict(xexternal)
    with args.expression.open() as file:
        header = next(csv.reader(file))
    joblib.dump(dict(genes=[header[index + 1] for index in genes], scaler=scaler, models=models,
                     baseline=y.mean(axis=0), drugs=drugs, settings=selected),
                args.output / "frozen_models.joblib")
    write(args.output / "tuning.csv", cv, list(cv[0]))

    observed = np.array([ctrp[model] for model in test])
    scores = [dict(model=name, lines=len(test), donors=len({patient[m] for m in test}),
                   **ranking_metrics(observed, estimate)) for name, estimate in predictions.items()]
    write(args.output / "metrics.csv", scores, list(scores[0]))
    rows = [dict(model_id=model, drug_id=drug, observed_auc=observed[i, j],
                 **{name: values[i, j] for name, values in predictions.items()})
            for i, model in enumerate(test) for j, drug in enumerate(drugs)]
    write(args.output / "predictions.csv", rows, list(rows[0]))

    donor_keys = sorted({patient[m] for m in test})
    donor_index = [donor_keys.index(patient[m]) for m in test]
    count = len(donor_keys)
    weights = np.random.default_rng(SEED).multinomial(count, np.full(count, 1 / count), size=10000)
    order = np.sign(observed[:, 0] - observed[:, 1])
    comparable = order != 0

    def resample(values, eligible):
        bins = np.bincount(donor_index, weights=values * eligible, minlength=count)
        denominator = np.bincount(donor_index, weights=eligible, minlength=count)
        return (weights @ bins) / (weights @ denominator), bins.sum() / denominator.sum()

    def pair_scores(estimate):
        expected = np.sign(estimate[:, 0] - estimate[:, 1])
        return (expected == order) + .5 * (expected == 0)

    reference = predictions["drug_mean"]
    differences = []
    for name in MODELS[1:]:
        estimate = predictions[name]
        for metric, values, eligible in (
            ("mae", (np.abs(estimate - observed) - np.abs(reference - observed)).mean(axis=1),
             np.ones(len(test), dtype=bool)),
            ("pairwise_accuracy", pair_scores(estimate) - pair_scores(reference), comparable),
        ):
            draws, delta = resample(values, eligible)
            low, high = np.percentile(draws, [2.5, 97.5])
            differences.append(dict(model=name, metric=metric, delta=delta, lower95=low, upper95=high,
                                    bootstrap_draws=len(draws), seed=SEED))
    write(args.output / "paired_uncertainty.csv", differences, list(differences[0]))


if __name__ == "__main__":
    main()
