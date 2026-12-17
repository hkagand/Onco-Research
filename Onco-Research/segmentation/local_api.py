"""Bounded local service for two aligned breast DCE-MRI NIfTI phases."""
import math
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore

LIMIT_PER_FILE = 160 * 1024 * 1024
LIMIT_VOXELS = 64_000_000
SLOT = BoundedSemaphore(1)
MODEL_ID = "zhang-duke-dce-3d"
MAX_PREDICTION_SECONDS = 1800


class NoCandidate(Exception):
    pass


def dependencies_available():
    from importlib.util import find_spec
    return all(find_spec(module) for module in ("numpy", "scipy", "nibabel", "torch"))


def write_volume(stream, size, path):
    first = stream.read(2)
    if len(first) != 2:
        raise ValueError("MR yüklemesi tamamlanmadı.")
    if first == b"\x1f\x8b":
        path = path.with_suffix(".nii.gz")
    else:
        path = path.with_suffix(".nii")
    with path.open("wb") as out:
        out.write(first)
        remaining = size - 2
        while remaining:
            chunk = stream.read(min(1024 * 1024, remaining))
            if not chunk:
                raise ValueError("MR yüklemesi tamamlanmadı.")
            out.write(chunk)
            remaining -= len(chunk)
    return path


def run(stream, pre_size, post_size):
    if not SLOT.acquire(blocking=False):
        raise RuntimeError("Bir MR bölütleme işlemi sürüyor.")
    try:
        with TemporaryDirectory(prefix="onco-mr-") as directory:
            here = Path(directory)
            pre = write_volume(stream, pre_size, here / "pre")
            post = write_volume(stream, post_size, here / "post")
            output = here / "mask.nii.gz"
            done = subprocess.run(
                [sys.executable, "-m", "segmentation.local_api", str(pre), str(post), str(output)],
                cwd=Path(__file__).resolve().parent.parent, capture_output=True, text=True,
                timeout=MAX_PREDICTION_SECONDS,
            )
            if done.returncode == 3:
                raise NoCandidate
            if done.returncode == 2:
                raise ValueError(done.stderr.strip())
            if done.returncode or not output.is_file():
                raise RuntimeError("Meme DCE modeli bu cihazda çalıştırılamadı. Sunucu günlüğünü kontrol edin.")
            return output.read_bytes()
    finally:
        SLOT.release()


def breast_mask(pre_path, post_path, output):
    import nibabel as nib
    import numpy as np
    from .breast import predict

    pre = nib.load(pre_path)
    post = nib.load(post_path)
    for scan in (pre, post):
        if len(scan.shape) != 3 or any(n < 8 for n in scan.shape) or math.prod(scan.shape) > LIMIT_VOXELS:
            raise ValueError("Her faz, desteklenen boyutta tek bir üç boyutlu NIfTI serisi olmalı.")
        if scan.header.get_xyzt_units()[0] != "mm" or not np.isfinite(scan.affine).all():
            raise ValueError("Her iki seride de geçerli milimetre birimi ve konum matrisi gerekli.")
    spacing = nib.affines.voxel_sizes(pre.affine)
    if not np.isfinite(spacing).all() or np.any(spacing==0) or abs(np.linalg.det(pre.affine[:3,:3])) < 1e-6:
        raise ValueError("MR konum matrisi tersinir olmalı.")
    if pre.shape != post.shape or not np.allclose(pre.affine, post.affine, rtol=0, atol=0.01):
        raise ValueError("Kontrast öncesi ve sonrası seriler aynı fiziksel konum ve gridde olmalı.")
    if np.any(spacing < 0.3) or np.any(spacing > 4.0) or math.prod(np.ceil(np.asarray(pre.shape)*spacing/0.7)) > 100_000_000:
        raise ValueError("Bu voksel boyutları veya fiziksel görüntü hacmi desteklenen DCE aralığının dışında.")
    original = nib.orientations.io_orientation(pre.affine)
    target = nib.orientations.axcodes2ornt(("L","P","S"))
    to_model = nib.orientations.ornt_transform(original,target)
    to_source = nib.orientations.ornt_transform(target,original)
    model_pre = pre.as_reoriented(to_model)
    model_post = post.as_reoriented(to_model)
    mask = predict(model_pre.get_fdata(dtype=np.float32), model_post.get_fdata(dtype=np.float32),
                   nib.affines.voxel_sizes(model_pre.affine))
    mask = nib.orientations.apply_orientation(mask,to_source)
    if not mask.any():
        raise NoCandidate
    result = nib.Nifti1Image(mask.astype("uint8"), pre.affine)
    result.header.set_xyzt_units("mm")
    result.set_sform(pre.affine, code=1)
    nib.save(result, output)


if __name__ == "__main__":
    try:
        breast_mask(*map(Path, sys.argv[1:]))
    except NoCandidate:
        sys.exit(3)
    except (ValueError, OSError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(2)
