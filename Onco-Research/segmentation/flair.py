"""Exploratory segmentation on prepared, near-isotropic brain FLAIR."""
import json
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

MODEL = Path(__file__).with_name("flair_model.json")


def features(volume):
    foreground = volume > 0
    brain = volume[foreground]
    if not brain.size or brain.std() <= 0 or not np.isfinite(volume).all():
        raise ValueError("FLAIR serisinde geçerli sinyal bulunamadı.")
    lo, hi = np.percentile(brain, [1, 95])
    if hi <= lo:
        raise ValueError("FLAIR serisinde yeterli sinyal değişimi yok.")
    z = np.where(foreground, (volume - np.median(brain)) / (hi - lo), 0).astype("float32")
    f = foreground.astype("float32")
    result = [z]
    for width in (1, 3, 6):
        support = ndi.gaussian_filter(f, width)
        local = ndi.gaussian_filter(z, width) / np.maximum(support, 1e-5)
        result.append(local)
    return foreground, result


def predict(volume, model=None):
    if model is None:
        model = json.loads(MODEL.read_text())
    foreground, maps = features(volume)
    score = np.full(volume.shape, model["intercept"], dtype="float32")
    for plane, weight in zip(maps, model["weights"]):
        score += plane * weight
    selected = (score >= model["threshold"]) & foreground
    labels, count = ndi.label(selected)
    if not count:
        return selected
    sizes = np.bincount(labels.ravel())
    keep = sizes >= model["minimum_voxels"]
    keep[0] = False
    return keep[labels]
