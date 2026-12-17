"""Train with two BraTS cases, evaluate excluded 01019. No datasets are bundled."""
import argparse
import json
from pathlib import Path

import nibabel as nib
import numpy as np
from sklearn.linear_model import LogisticRegression

from flair import MODEL, features, predict


def load(root, case, kind):
    stem = "BraTS2021_" + case
    return nib.load(root / stem / (stem + "_" + kind + ".nii.gz")).get_fdata(dtype=np.float32)


def metrics(prediction, reference):
    intersection = int(np.count_nonzero(prediction & reference))
    predicted, actual = int(prediction.sum()), int(reference.sum())
    return {"predicted_voxels":predicted, "reference_voxels":actual, "intersection":intersection,
            "dice":2 * intersection / (predicted + actual),
            "sensitivity":intersection / actual,
            "precision":intersection / predicted if predicted else None}


def main(root):
    rng = np.random.default_rng(1017)
    matrices, labels = [], []
    for case in ("01017", "01018"):
        volume = load(root, case, "flair")
        reference = load(root, case, "seg") > 0
        foreground, maps = features(volume)
        indices = rng.choice(np.flatnonzero(foreground), 160_000, replace=False)
        matrices.append(np.stack([p.ravel()[indices] for p in maps], axis=-1))
        labels.append(reference.ravel()[indices])
    model = LogisticRegression(random_state=1017, max_iter=120, class_weight="balanced")
    model.fit(np.concatenate(matrices), np.concatenate(labels))
    record = {"version":"flair-logistic-1",
              "training_cases":["01017","01018"],"intercept":float(model.intercept_[0]),
              "weights":model.coef_[0].tolist(),"threshold":0.0,"minimum_voxels":500}
    test = load(root, "01019", "flair")
    reference = load(root, "01019", "seg") > 0
    report = {"case":"01019","evaluation":"Excluded from fitting. Previously used by project for imaging.",
              **metrics(predict(test, record), reference)}
    MODEL.write_text(json.dumps(record, indent=2) + "\n")
    MODEL.with_name("flair_v1_check.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("brats_directory", type=Path)
    main(parser.parse_args().brats_directory)
