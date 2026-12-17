"""CPU/MPS adapter for Zhang et al.'s published research checkpoint."""
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

WEIGHTS = Path(__file__).with_name("duke")


def normalize(image):
    low, high = np.percentile(image, (0.1, 99.9))
    if high <= low:
        raise ValueError("DCE-MR serisinde yeterli sinyal değişimi yok.")
    result = np.clip(image, low, high).astype("float32")
    result -= result.mean()
    result /= result.std()
    return result


def patch_prediction(model, channels, step, margin, device, region=None):
    import torch

    shape = channels.shape[1:]
    stops = [range(0, size, step) for size in shape]
    ends = [(-size) % step for size in shape]
    pads = [(0, 0)] + [(margin, end + margin) for end in ends]
    padded = np.pad(channels, pads)
    result = np.zeros(tuple(size + end for size, end in zip(shape, ends)), dtype="float32")
    width = step + 2 * margin
    with torch.inference_mode():
        for x in stops[0]:
            for y in stops[1]:
                for z in stops[2]:
                    if region is not None and not region[x:x+step, y:y+step, z:z+step].any():
                        continue
                    chunk = padded[:, x:x+width, y:y+width, z:z+width]
                    tensor = torch.from_numpy(np.ascontiguousarray(chunk[None])).to(device)
                    result[x:x+step, y:y+step, z:z+step] = model(tensor)[0, 0].cpu().numpy()
    return result[:shape[0], :shape[1], :shape[2]]


def zoom_to(image, shape):
    ratio = np.asarray(shape) / image.shape
    return ndi.zoom(image, ratio, order=1)


def predict(pre, post, xyz_spacing):
    import torch
    from .duke.Models_3D import ModelBreast, ModelTumor

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    torch.set_num_threads(4)

    def model(filename, network):
        path = WEIGHTS / filename
        network.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
        return network.eval().to(device)

    spacing = np.asarray(xyz_spacing)[::-1]
    pre, post = pre.T, post.T
    if not np.isfinite(pre).all() or not np.isfinite(post).all():
        raise ValueError("MR serilerinde geçersiz piksel değerleri var.")
    difference = post - pre
    breast_input = ndi.zoom(normalize(pre), spacing / 1.5, order=1)
    breast = model("model_breast.pth", ModelBreast(1, 1))
    outline = patch_prediction(breast, breast_input[None], 52, 44, device)
    del breast
    outline = zoom_to(outline, pre.shape) > 0.5
    if not np.any(outline):
        return np.zeros(pre.T.shape, dtype=bool)

    # The reference network operates natively at about 0.7 mm in z/y/x.
    channels = np.stack([ndi.zoom(normalize(difference), spacing / 0.7, order=1),
                         ndi.zoom(normalize(post), spacing / 0.7, order=1),
                         ndi.zoom(outline.astype("float32"), spacing / 0.7, order=1)])
    # In line with the mask-guided architecture, skip tiles wholly
    # outside the breast outline. Add a small margin on this model grid.
    region = ndi.maximum_filter(channels[2], size=9) > 0.5
    first = model("model_tumor_1st.pth", ModelTumor(3, 1))
    initial = patch_prediction(first, channels, 84, 20, device, region)
    del first
    initial[initial < 0.01] = 0
    channels[2] = initial
    final_model = model("model_tumor_2nd.pth", ModelTumor(3, 1))
    probability = patch_prediction(final_model, channels, 84, 20, device, region)
    return (zoom_to(probability, pre.shape) > 0.5).T
