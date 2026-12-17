"""Verify DICOM conversion against a synthetic MR volume with known coordinates."""
import argparse
from pathlib import Path
import subprocess
import sys

import nibabel as nib
import numpy as np
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, MRImageStorage, generate_uid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("converter", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = args.output / "dicom"
    source.mkdir(parents=True)
    study, series, frame = (generate_uid() for _ in range(3))
    x, y, z = np.indices((9, 8, 7))
    values = (100 * z + 10 * y + x).astype("<u2")
    for index in reversed(range(values.shape[2])):
        meta = FileMetaDataset()
        meta.MediaStorageSOPClassUID = MRImageStorage
        meta.MediaStorageSOPInstanceUID = generate_uid()
        meta.TransferSyntaxUID = ExplicitVRLittleEndian
        file = source / f"slice-{6 - index}.dcm"
        ds = FileDataset(file, {}, file_meta=meta, preamble=bytes(128))
        ds.SOPClassUID = MRImageStorage
        ds.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
        ds.StudyInstanceUID, ds.SeriesInstanceUID, ds.FrameOfReferenceUID = study, series, frame
        ds.Modality, ds.PatientID, ds.PatientName = "MR", "SYNTHETIC", "SYNTHETIC"
        ds.SeriesNumber, ds.InstanceNumber = 1, index + 1
        ds.Rows, ds.Columns = values.shape[1], values.shape[0]
        ds.PixelSpacing, ds.SliceThickness = [3, 2], 4
        ds.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]
        ds.ImagePositionPatient = [11, 22, 33 + 4 * index]
        ds.BitsAllocated, ds.BitsStored, ds.HighBit = 16, 16, 15
        ds.PixelRepresentation, ds.SamplesPerPixel = 0, 1
        ds.PhotometricInterpretation = "MONOCHROME2"
        ds.PixelData = values[:, :, index].T.copy().tobytes()
        ds.save_as(file, enforce_file_format=True)

    subprocess.run([str(args.converter.resolve()), "-b", "n", "-z", "n", "-f", "converted",
                    "-o", str(args.output), str(source)], check=True)
    image = nib.load(args.output / "converted.nii")
    reference = np.diag([-2., -3., 4., 1.])
    reference[:3, 3] = [-11, -22, 33]
    grid = np.indices(image.shape).reshape(3, -1).T
    world = nib.affines.apply_affine(image.affine, grid)
    source_grid = nib.affines.apply_affine(np.linalg.inv(reference), world)
    indices = np.rint(source_grid).astype(int).T
    np.testing.assert_allclose(source_grid, indices.T, atol=1e-6, rtol=0)
    np.testing.assert_array_equal(np.asarray(image.dataobj).ravel(), values[tuple(indices)])
    if len(np.unique(indices.T, axis=0)) != values.size:
        raise ValueError("DICOM conversion did not preserve the full voxel grid")
    mask = ((indices[0] >= 2) & (indices[0] < 5) &
            (indices[1] >= 1) & (indices[1] < 5) &
            (indices[2] >= 3) & (indices[2] < 5))
    labels = nib.Nifti1Image(mask.reshape(image.shape).astype(np.uint8), image.affine)
    labels.header.set_xyzt_units("mm")
    label_path = args.output / "synthetic_mask.nii"
    nib.save(labels, label_path)
    comparison = Path(__file__).with_name("compare_public_mri.py")
    subprocess.run([sys.executable, str(comparison), str(args.output / "converted.nii"),
                    str(label_path), str(args.output / "comparison.json")],
                   cwd=comparison.resolve().parents[1], check=True)
    print(f"Verified all {values.size} DICOM voxels by physical coordinates.")


if __name__ == "__main__":
    main()
