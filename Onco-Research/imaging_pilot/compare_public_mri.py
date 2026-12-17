"""Compare the app's geometry with NiBabel on one matched MRI/label pair."""
import argparse
import gzip
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

import nibabel as nib
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("image", "labels", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--binary-mask-out", type=Path)
    args = parser.parse_args()
    image, labels = map(nib.load, (args.image, args.labels))
    if len(image.shape) != 3 or image.shape != labels.shape:
        raise ValueError("Expected matched 3D image and label shape")
    if not np.allclose(image.affine, labels.affine, atol=1e-6, rtol=0):
        raise ValueError("Image and label affines do not match")
    if any(item.header.get_xyzt_units()[0] != "mm" for item in (image, labels)):
        raise ValueError("Expected millimetre units")
    values = np.asarray(labels.dataobj)
    unique, counts = np.unique(values, return_counts=True)
    if not np.all(np.isfinite(unique)) or np.any(unique < 0):
        raise ValueError("Invalid labels")
    mask = values > 0
    points = np.argwhere(mask)
    if not len(points):
        raise ValueError("Empty segmentation")
    expected = dict(voxels=len(points),
                    volume_ml=float(len(points) * abs(np.linalg.det(labels.affine[:3, :3])) / 1000),
                    extent_mm=((np.ptp(points, axis=0) + 1) * np.linalg.norm(labels.affine[:3, :3], axis=0)).tolist())
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        scan = folder / "scan.nii"
        scan.write_bytes(gzip.decompress(args.image.read_bytes()) if args.image.suffix == ".gz"
                         else args.image.read_bytes())
        binary = folder / "mask.nii"
        out = nib.Nifti1Image(mask.astype(np.uint8), labels.affine)
        out.header.set_xyzt_units("mm")
        nib.save(out, binary)
        if args.binary_mask_out:
            nib.save(out, args.binary_mask_out)
        probe = subprocess.check_output(["swift", "-module-cache-path", str(folder / "swift_cache"),
                                         "imaging_pilot/probe_geometry.swift", str(scan), str(binary)], text=True)
    app = json.loads(probe)
    assert app["aligned"] and tuple(app["image_shape"]) == tuple(app["mask_shape"]) == image.shape
    assert np.allclose(app["image_affine"], image.affine[:3], atol=1e-6, rtol=0)
    assert np.allclose(app["mask_affine"], labels.affine[:3], atol=1e-6, rtol=0)
    assert app["slice_counts"] == [int(mask[:, :, z].sum()) for z in app["slice_indices"]]
    assert app["voxels"] == expected["voxels"]
    for key in ("volume_ml", "extent_mm"):
        assert np.allclose(app[key], expected[key], atol=1e-6, rtol=0), key
    result = dict(source_files={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in (args.image, args.labels)},
                  nibabel=nib.__version__, shape=image.shape, orientation=nib.aff2axcodes(image.affine),
                  original_labels={int(v): int(c) for v, c in zip(unique, counts)},
                  binary_mask_rule="all positive labels", reference=expected, app=app)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(expected)


if __name__ == "__main__":
    main()
