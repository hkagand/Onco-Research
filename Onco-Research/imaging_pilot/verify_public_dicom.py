"""Compare public dcm_qa TotalReadoutTime conversions with published NIfTI references."""
import argparse
from pathlib import Path
import subprocess
import tempfile

import nibabel as nib
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("converter", type=Path)
    parser.add_argument("dataset", type=Path)
    args = parser.parse_args()
    source = args.dataset / "In" / "TotalReadoutTime"
    references = args.dataset / "Ref"

    with tempfile.TemporaryDirectory() as directory:
        subprocess.run([str(args.converter.resolve()), "-b", "n", "-z", "n", "-f", "%p_%s",
                        "-o", directory, str(source)], check=True, capture_output=True)
        converted = sorted(Path(directory).glob("*.nii"))
        expected = sorted(path for path in references.glob("*.nii")
                          if "PEres" in path.name)
        if [path.name for path in converted] != [path.name for path in expected]:
            raise ValueError("The converted and reference series sets differ")

        voxels = 0
        for actual, reference in zip(converted, expected, strict=True):
            image, baseline = nib.load(actual), nib.load(reference)
            np.testing.assert_array_equal(image.affine, baseline.affine, err_msg=actual.name)
            np.testing.assert_array_equal(np.asarray(image.dataobj), np.asarray(baseline.dataobj),
                                          err_msg=actual.name)
            voxels += int(np.prod(image.shape))
        print(f"Verified {len(converted)} volumes and {voxels:,} voxels against dcm_qa references.")


if __name__ == "__main__":
    main()
