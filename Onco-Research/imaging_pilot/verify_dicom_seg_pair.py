"""Map a single binary DICOM SEG label into the converted source MR grid."""
import argparse
import json
from pathlib import Path

import nibabel as nib
import numpy as np
from pydicom import dcmread


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "seg", "converted", "mask"):
        parser.add_argument(name, type=Path)
    parser.add_argument("segment", type=int)
    args = parser.parse_args()

    seg = dcmread(args.seg)
    image = nib.load(args.converted)
    require(seg.SegmentationType == "BINARY" and len(image.shape) == 3,
            "Expected binary SEG and one 3D NIfTI")
    series, = seg.ReferencedSeriesSequence
    sources = {}
    for path in sorted(args.source.rglob("*.dcm")):
        mr = dcmread(path, stop_before_pixels=True)
        require(mr.Modality == "MR" and mr.SeriesInstanceUID == series.SeriesInstanceUID
                and mr.FrameOfReferenceUID == seg.FrameOfReferenceUID,
                "Input MR does not match the SEG series or frame of reference")
        require(mr.SOPInstanceUID not in sources, "Duplicate source instance")
        sources[mr.SOPInstanceUID] = mr
    require(bool(sources), "No source DICOM files")

    transform = np.linalg.inv(image.affine) @ np.diag([-1, -1, 1, 1])
    shared = seg.SharedFunctionalGroupsSequence[0]
    output = np.zeros(image.shape, dtype=np.uint8)
    selected_frames = 0
    for frame, pixels in zip(seg.PerFrameFunctionalGroupsSequence, seg.pixel_array, strict=True):
        if frame.SegmentIdentificationSequence[0].ReferencedSegmentNumber != args.segment:
            continue
        selected_frames += 1
        source_ref, = frame.DerivationImageSequence[0].SourceImageSequence
        mr = sources.get(source_ref.ReferencedSOPInstanceUID)
        require(mr is not None, "Missing MR instance referenced by SEG frame")
        origin = np.asarray(frame.PlanePositionSequence[0].ImagePositionPatient, dtype=float)
        orientation = np.asarray((frame if "PlaneOrientationSequence" in frame else shared)
                                 .PlaneOrientationSequence[0].ImageOrientationPatient, dtype=float)
        spacing = np.asarray((frame if "PixelMeasuresSequence" in frame else shared)
                             .PixelMeasuresSequence[0].PixelSpacing, dtype=float)
        np.testing.assert_allclose(origin, np.asarray(mr.ImagePositionPatient, dtype=float), atol=0.01, rtol=0)
        np.testing.assert_allclose(orientation, np.asarray(mr.ImageOrientationPatient, dtype=float), atol=1e-5, rtol=0)
        np.testing.assert_allclose(spacing, np.asarray(mr.PixelSpacing, dtype=float), atol=1e-5, rtol=0)
        require(pixels.shape == (mr.Rows, mr.Columns), "SEG frame dimensions differ from source MR")
        rows, columns = np.nonzero(pixels)
        points = origin + columns[:, None] * spacing[1] * orientation[:3]
        points += rows[:, None] * spacing[0] * orientation[3:]
        grid = nib.affines.apply_affine(transform, points)
        indices = np.rint(grid).astype(int)
        np.testing.assert_allclose(grid, indices, atol=0.01, rtol=0)
        require(np.all(indices >= 0) and np.all(indices < image.shape),
                "SEG voxel falls outside the converted MR")
        require(np.unique(indices, axis=0).shape[0] == len(indices), "SEG grid mapping is not one-to-one")
        require(not np.any(output[tuple(indices.T)]), "Duplicate positive voxels across SEG frames")
        output[tuple(indices.T)] = 1
    require(np.any(output), "Requested segment is empty or missing")
    require(not args.mask.exists(), "Choose a new mask file")
    mask = nib.Nifti1Image(output, image.affine)
    mask.header.set_xyzt_units("mm")
    nib.save(mask, args.mask)
    print(json.dumps(dict(mr_instances=len(sources), selected_frames=selected_frames,
                          mask_voxels=int(output.sum()), shape=image.shape)))


if __name__ == "__main__":
    main()
