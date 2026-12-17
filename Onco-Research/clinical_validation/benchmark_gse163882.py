"""Nested cross-validation for observed pCR in GSE163882."""
import argparse
import csv
import gzip
import json
from pathlib import Path

import numpy as np
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.feature_selection import SelectKBest, VarianceThreshold, f_classif
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from audit_gse163882 import RECEPTORS, RESPONSE, audit, load_sample_metadata


def load_expression(path, ids):
    with gzip.open(path, "rt", newline="") as file:
        reader = csv.reader(file)
        positions = {name: index for index, name in enumerate(next(reader))}
        ordered = [positions[sample] for sample in ids]
        matrix = np.asarray([[float(row[index]) for index in ordered] for row in reader])
    if not np.isfinite(matrix).all() or np.min(matrix) < 0:
        raise ValueError("Expected finite nonnegative expression")
    return np.log2(1 + matrix.T)


def models(clinical_width=6):
    clinical = [
        ("age", Pipeline([("fill", SimpleImputer(strategy="median")),
                          ("scale", StandardScaler())]), [0]),
        ("categories", OneHotEncoder(handle_unknown="ignore", sparse_output=False), slice(1, clinical_width)),
    ]
    rna = ("rna", Pipeline([("variance", VarianceThreshold()),
                            ("select", SelectKBest(f_classif, k=50)),
                            ("scale", StandardScaler())]), slice(clinical_width, None))
    for name, features in (("clinical", clinical), ("clinical_plus_rnaseq", clinical + [rna])):
        yield name, Pipeline([
            ("features", ColumnTransformer(features)),
            ("classifier", LogisticRegression(max_iter=1000)),
        ])


def metrics(y, probability):
    return dict(auroc=roc_auc_score(y, probability),
                average_precision=average_precision_score(y, probability),
                brier=brier_score_loss(y, probability))


def benchmark(metadata, expression):
    source = audit(metadata, expression)
    ids, fields = load_sample_metadata(metadata)
    age = [float(value) if value != "NA" else np.nan for value in fields["age"]]
    categories = [fields[key] for key in (*RECEPTORS, "tumor grage", "breast cancer stage")]
    clinical = np.column_stack([age, *categories]).astype(object)
    clinical[:, 0] = age
    y = np.asarray([value == "pCR" for value in fields[RESPONSE]], dtype=int)
    x = np.column_stack([clinical, load_expression(expression, ids)])
    outer = StratifiedKFold(5, shuffle=True, random_state=163882)
    predictions = {name: np.zeros(len(y)) for name in ("prevalence", "clinical", "clinical_plus_rnaseq")}
    folds = []
    for index, (train, test) in enumerate(outer.split(x, y), 1):
        predictions["prevalence"][test] = y[train].mean()
        record = dict(fold=index, train_n=len(train), test_n=len(test))
        inner = StratifiedKFold(3, shuffle=True, random_state=163882 + index)
        for name, estimator in models():
            design = x[:, :6] if name == "clinical" else x
            search = GridSearchCV(estimator, {"classifier__C": [0.01, 0.1, 1.0, 10.0]},
                                  cv=inner, scoring="roc_auc", error_score="raise")
            search.fit(design[train], y[train])
            predictions[name][test] = search.predict_proba(design[test])[:, 1]
            record[name] = dict(C=search.best_params_["classifier__C"],
                                **metrics(y[test], predictions[name][test]))
        folds.append(record)
    scores = {name: metrics(y, p) for name, p in predictions.items()}
    return dict(accession=source["accession"], source_sha256=source["sha256"],
                n=len(y), pcr=int(y.sum()), sklearn=sklearn.__version__,
                validation="5 outer / 3 inner stratified folds, sample-level",
                scores=scores, folds=folds)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("expression", type=Path)
    args = parser.parse_args()
    print(json.dumps(benchmark(args.metadata, args.expression), indent=2))
