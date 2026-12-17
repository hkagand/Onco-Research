"""Exploratory cross-fit residualized comparison of fixed and score-varying effects."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold

from benchmark_brightness_signature import load_trial, standardized_score


def comparison(metadata, expression, frozen):
    x, treatment, y, weights = load_trial(metadata, expression, frozen)
    strata = 2 * treatment + y
    outer = StratifiedKFold(5, shuffle=True, random_state=164458)
    centered_arm = treatment - 0.5
    loss_constant, loss_shrunk = np.zeros(len(y)), np.zeros(len(y))
    folds = []
    for index, (train, test) in enumerate(outer.split(x, strata), 1):
        score = standardized_score(x, train, weights).reshape(-1, 1)
        nuisance = np.zeros(len(train))
        inner = StratifiedKFold(4, shuffle=True, random_state=164458 + index)
        for fit, evaluate in inner.split(score[train], strata[train]):
            prognostic = LogisticRegression(C=1.0)
            prognostic.fit(score[train[fit]], y[train[fit]])
            nuisance[evaluate] = prognostic.predict_proba(score[train[evaluate]])[:, 1]
        prognostic = LogisticRegression(C=1.0).fit(score[train], y[train])
        test_residual = y[test] - prognostic.predict_proba(score[test])[:, 1]
        target = (y[train] - nuisance) / centered_arm[train]
        intercept = target.mean()
        train_score = score[train, 0]
        # Fixed penalty n, half the unpenalized slope for a unit-variance score.
        slope = train_score @ (target - intercept) / (train_score @ train_score + len(train))
        variable = np.clip(intercept + slope * score[test, 0], -1, 1)
        loss_constant[test] = (test_residual - centered_arm[test] * intercept) ** 2
        loss_shrunk[test] = (test_residual - centered_arm[test] * variable) ** 2
        folds.append(dict(n=len(test), baseline_r_loss=float(loss_constant[test].mean()),
                          signature_r_loss=float(loss_shrunk[test].mean()), slope=float(slope)))
    return dict(n=len(y), included_genes=x.shape[1], contrast="B versus C",
                baseline_r_loss=float(loss_constant.mean()), signature_r_loss=float(loss_shrunk.mean()),
                delta_r_loss=float((loss_shrunk - loss_constant).mean()), folds=folds,
                source_sha256={key: hashlib.sha256(path.read_bytes()).hexdigest()
                               for key, path in (("metadata", metadata), ("expression", expression),
                                                 ("frozen", frozen))})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("metadata", "expression", "frozen"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(comparison(args.metadata, args.expression, args.frozen), indent=2))
