"""Test GSE163882-trained pCR models on pretreatment GSE123845 samples."""
import argparse
from collections import Counter
import csv
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import sklearn
from scipy.optimize import brentq
from scipy.special import expit, logit
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold

from audit_gse163882 import RECEPTORS, RESPONSE, load_sample_metadata
from benchmark_gse163882 import metrics, models

EXTERNAL_RECEPTORS = ("er_status_diagnosis", "pr_status_diagnosis", "her2_status_diagnosis")


def cohort(metadata, external):
    ids, fields = load_sample_metadata(metadata)
    receptors = EXTERNAL_RECEPTORS if external else RECEPTORS
    states = {"0": "N", "1": "P"} if external else {"N": "N", "P": "P"}
    clinical, samples, outcomes = [], [], []
    baseline = [i for i in range(len(ids)) if not external or fields["time"][i] == "T1"]
    for index in baseline:
        receptor_values = [fields[key][index] for key in receptors]
        if any(value not in states for value in receptor_values):
            continue
        age = fields["age"][index]
        response = fields["pcr_status" if external else RESPONSE][index]
        valid, positive = ({"0", "1"}, "0") if external else ({"pCR", "RD"}, "pCR")
        if response not in valid:
            raise ValueError("Unexpected pCR label")
        clinical.append([float(age) if age != "NA" else np.nan,
                         *(states[value] for value in receptor_values)])
        samples.append(ids[index])
        outcomes.append(int(response == positive))
    if external and len({sample.rsplit("_", 1)[0] for sample in samples}) != len(samples):
        raise ValueError("Repeated external patient")
    return samples, np.asarray(clinical, dtype=object), np.asarray(outcomes), len(baseline)


def genes(path, ids, annotated):
    with gzip.open(path, "rt", newline="") as file:
        reader = csv.reader(file)
        header = next(reader)
        columns = [header.index(sample) for sample in ids]
        symbols, rows = [], []
        for row in reader:
            symbol = row[-1] if annotated else row[0]
            symbols.append(symbol)
            rows.append([float(row[index]) for index in columns])
    counts = Counter(symbols)
    return {symbol: np.asarray(row) for symbol, row in zip(symbols, rows, strict=True)
            if symbol and counts[symbol] == 1}


def design(clinical, expression, common):
    matrix = np.stack([expression[symbol] for symbol in common], axis=1)
    if not np.isfinite(matrix).all() or np.min(matrix) < 0:
        raise ValueError("Nonfinite or negative expression")
    return np.column_stack([clinical, np.log2(1 + matrix)])


def delta_interval(outcomes, clinical, joint):
    rng = np.random.default_rng(123845)
    negative, positive = (np.flatnonzero(outcomes == label) for label in (0, 1))
    deltas = []
    for _ in range(2000):
        idx = np.concatenate([rng.choice(group, size=len(group), replace=True)
                              for group in (negative, positive)])
        deltas.append(roc_auc_score(outcomes[idx], joint[idx]) -
                      roc_auc_score(outcomes[idx], clinical[idx]))
    return np.quantile(deltas, [0.025, 0.975]).tolist()


def freeze(estimator, selected_symbols):
    features = estimator.named_steps["features"].named_transformers_
    age = features["age"]
    classifier = estimator.named_steps["classifier"]
    frozen = dict(age_fill=float(age.named_steps["fill"].statistics_[0]),
                  age_center=float(age.named_steps["scale"].mean_[0]),
                  age_scale=float(age.named_steps["scale"].scale_[0]),
                  receptor_levels=[levels.tolist() for levels in features["categories"].categories_],
                  coefficients=classifier.coef_[0].tolist(), intercept=float(classifier.intercept_[0]))
    if selected_symbols:
        scale = features["rna"].named_steps["scale"]
        frozen.update(symbols=selected_symbols, rna_center=scale.mean_.tolist(),
                      rna_scale=scale.scale_.tolist())
    return frozen


def frozen_predict(model, clinical, expression):
    age = np.asarray(clinical[:, 0], dtype=float)
    age = np.where(np.isnan(age), model["age_fill"], age)
    levels = [clinical[:, index] == value for index, categories in
              enumerate(model["receptor_levels"], 1) for value in categories]
    columns = [(age - model["age_center"]) / model["age_scale"], *levels]
    if "symbols" in model:
        rna = np.log2(1 + np.stack([expression[symbol] for symbol in model["symbols"]], axis=1))
        standardized = (rna - model["rna_center"]) / model["rna_scale"]
        columns.extend(standardized.T)
    return expit(np.column_stack(columns) @ model["coefficients"] + model["intercept"])


def calibration(y, probability):
    logits = logit(probability)
    intercept = brentq(lambda offset: expit(logits + offset).mean() - y.mean(), -40, 40)
    slope_model = LogisticRegression(C=np.inf, max_iter=1000, tol=1e-10)
    slope_model.fit(logits[:, None], y)
    return dict(observed_rate=float(y.mean()), mean_probability=float(probability.mean()),
                intercept=float(intercept), slope=float(slope_model.coef_[0, 0]))


def transfer(args):
    train_ids, train_clinical, y_train, _ = cohort(args.train_metadata, False)
    test_ids, test_clinical, y_test, baseline_n = cohort(args.test_metadata, True)
    train_genes = genes(args.train_expression, train_ids, True)
    test_genes = genes(args.test_expression, test_ids, False)
    common = sorted(train_genes.keys() & test_genes.keys())
    train, test = design(train_clinical, train_genes, common), design(test_clinical, test_genes, common)
    inner = StratifiedKFold(5, shuffle=True, random_state=163882)
    predictions = {"prevalence": np.full(len(y_test), y_train.mean())}
    selected, selected_genes, frozen = {}, [], {}
    for name, estimator in models(clinical_width=4):
        search = GridSearchCV(estimator, {"classifier__C": [0.01, 0.1, 1.0, 10.0]},
                              cv=inner, scoring="roc_auc", error_score="raise")
        train_design, test_design = (train[:, :4], test[:, :4]) if name == "clinical" else (train, test)
        search.fit(train_design, y_train)
        selected[name] = search.best_params_["classifier__C"]
        if name == "clinical_plus_rnaseq":
            rna = search.best_estimator_.named_steps["features"].named_transformers_["rna"]
            variable = np.asarray(common)[rna.named_steps["variance"].get_support()]
            selected_genes = variable[rna.named_steps["select"].get_support()].tolist()
        predictions[name] = search.predict_proba(test_design)[:, 1]
        frozen[name] = freeze(search.best_estimator_, selected_genes)
        replay = frozen_predict(frozen[name], test_clinical, test_genes)
        np.testing.assert_allclose(replay, predictions[name], atol=1e-12, rtol=0)
    scores = {name: metrics(y_test, values) for name, values in predictions.items()}
    summary = dict(train_n=len(y_train), test_baseline_n=baseline_n, test_n=len(y_test),
                test_pcr=int(y_test.sum()), shared_unique_symbols=len(common), selected_C=selected,
                selected_rna_symbols=selected_genes, sklearn=sklearn.__version__,
                scores=scores, delta_auroc=scores["clinical_plus_rnaseq"]["auroc"] - scores["clinical"]["auroc"],
                delta_auroc_95pct_interval=delta_interval(y_test, predictions["clinical"],
                                                        predictions["clinical_plus_rnaseq"]),
                source_sha256={name: hashlib.sha256(path.read_bytes()).hexdigest()
                               for name, path in vars(args).items() if name != "freeze_output"})
    summary["calibration"] = {name: calibration(y_test, predictions[name]) for name in frozen}
    if args.freeze_output:
        package = dict(training_accession="GSE163882", sklearn=sklearn.__version__,
                       source_sha256={key: value for key, value in summary["source_sha256"].items()
                                      if key.startswith("train_")},
                       models=frozen)
        with args.freeze_output.open("x") as file:
            json.dump(package, file, indent=2)
            file.write("\n")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("train_metadata", "train_expression", "test_metadata", "test_expression"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--freeze-output", type=Path)
    print(json.dumps(transfer(parser.parse_args()), indent=2))
