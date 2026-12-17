"""Compare models on the previously recorded GDSC2 outer donor folds."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
import sklearn
import xgboost
from scipy.stats import spearmanr
from sklearn.compose import TransformedTargetRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import StandardScaler


def read_rows(path):
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


def write_rows(path, rows):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def load_expression(path, included):
    values = {}
    with path.open(newline="") as file:
        reader = csv.reader(file)
        header = next(reader)
        if header[0] not in ("", "ModelID") or len(set(header)) != len(header):
            raise ValueError("Invalid expression header")
        for row in reader:
            if row[0] in included:
                if row[0] in values or len(row) != len(header):
                    raise ValueError(f"Invalid expression row: {row[0]}")
                values[row[0]] = np.asarray(row[1:], dtype=np.float64)
    if set(values) != included or not all(np.isfinite(row).all() for row in values.values()):
        raise ValueError("Incomplete cohort expression")
    return values


def panel(x, training, other):
    var = np.var(x[training], axis=0)
    genes = np.argsort(-var, kind="stable")[:256]
    genes = genes[var[genes] > 0]
    if not len(genes):
        raise ValueError("No variable genes")
    fitted = x[training][:, genes]
    scaler = StandardScaler().fit(fitted)
    return scaler.transform(fitted), scaler.transform(x[other][:, genes])


def build(name, setting, n, seed):
    if name == "ridge":
        return Ridge(alpha=setting * n)
    if name == "mlp":
        alpha, epochs = setting
        return TransformedTargetRegressor(
            regressor=MLPRegressor(hidden_layer_sizes=(32, 16, 8), activation="relu",
                                   solver="adam", alpha=alpha, max_iter=epochs,
                                   batch_size=32, n_iter_no_change=epochs,
                                   random_state=seed),
            transformer=StandardScaler(),
        )
    if name == "random_forest":
        return RandomForestRegressor(n_estimators=160, min_samples_leaf=setting,
                                     max_features="sqrt", random_state=seed, n_jobs=2)
    return xgboost.XGBRegressor(n_estimators=120, learning_rate=.05, max_depth=setting,
                                reg_lambda=1, subsample=.8, colsample_bytree=.8,
                                objective="reg:squarederror", tree_method="hist",
                                random_state=seed, n_jobs=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("expression", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--deep", action="store_true", help="Benchmark three-layer MLP against Ridge")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    folds = read_rows(Path(__file__).resolve().parent / "validation/predictions.csv")
    values = load_expression(args.expression, {row["model_id"] for row in folds})
    grid = {"ridge": (.1, 1, 10), "random_forest": (3, 8),
            "xgboost": (1, 2, 3)}
    if args.deep:
        grid = {"ridge": (.1, 1, 10), "mlp": ((1, 40), (1, 80), (10, 40), (10, 80))}
    predictions, params, metrics = [], [], []
    for repeat in sorted({int(row["repeat_id"]) for row in folds}):
        subset = sorted((r for r in folds if int(r["repeat_id"]) == repeat),
                        key=lambda r: r["model_id"])
        ids = [r["model_id"] for r in subset]
        groups = np.array([r["group_id"] for r in subset])
        if len(ids) != len(set(ids)) or len(ids) != 472:
            raise ValueError("Unexpected outer cohort")
        x = np.stack([values[model] for model in ids])
        y = np.array([float(r["auc"]) for r in subset])
        outer = np.array([int(r["fold"]) for r in subset])
        pred = {name: np.empty(len(y)) for name in grid}
        for fold in sorted(set(outer)):
            seed = 2400 + 10 * repeat + int(fold)
            train, test = np.flatnonzero(outer != fold), np.flatnonzero(outer == fold)
            if set(groups[train]).intersection(groups[test]):
                raise ValueError("Donor leakage in outer folds")
            inner = GroupShuffleSplit(n_splits=1, test_size=.2, random_state=seed)
            ti, vi = next(inner.split(train, groups=groups[train]))
            fit, val = train[ti], train[vi]
            xfit, xval = panel(x, fit, val)
            xtrain, xtest = panel(x, train, test)
            for name, settings in grid.items():
                losses = []
                for setting in settings:
                    model = build(name, setting, len(fit), seed).fit(xfit, y[fit])
                    losses.append(np.mean(np.abs(model.predict(xval) - y[val])))
                setting = settings[int(np.argmin(losses))]
                model = build(name, setting, len(train), seed).fit(xtrain, y[train])
                pred[name][test] = model.predict(xtest)
                params.append(dict(repeat=repeat, fold=fold, model=name, setting=setting,
                                   inner_mae=min(losses)))
        pred["lineage_only"] = np.array([float(r["lineage_only"]) for r in subset])
        for name, estimate in pred.items():
            error = estimate - y
            metrics.append(dict(repeat=repeat, model=name, n=len(y),
                                mae=np.mean(np.abs(error)), rmse=np.sqrt(np.mean(error**2)),
                                spearman=spearmanr(estimate, y).statistic))
        for i, row in enumerate(subset):
            predictions.append(dict(repeat=repeat, fold=outer[i], model_id=ids[i], auc=y[i],
                                    **{name: estimate[i] for name, estimate in pred.items()}))
        print(f"Repeat {repeat}: {len(y)} out-of-fold predictions", flush=True)
    summary = []
    for name in (*grid, "lineage_only"):
        selected = [row for row in metrics if row["model"] == name]
        summary.append(dict(model=name,
                            **{key: float(np.mean([row[key] for row in selected]))
                               for key in ("mae", "rmse", "spearman")}))
    args.output.mkdir()
    for name, rows in (("summary", summary), ("repeated_metrics", metrics),
                       ("predictions", predictions), ("tuning", params)):
        write_rows(args.output / f"{name}.csv", rows)
    provenance = {"numpy": np.__version__, "scikit-learn": sklearn.__version__,
                  "xgboost": xgboost.__version__,
                  "scope": "GDSC2 retrospective internal comparison; no CTRPv2 model selection",
                  "settings": grid, "mlp_hidden_layers": [32, 16, 8] if args.deep else None}
    (args.output / "run.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print(summary)


if __name__ == "__main__":
    main()
