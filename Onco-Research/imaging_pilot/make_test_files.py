"""Write synthetic NIfTI-1 files with known voxel and orientation properties."""
import argparse
import gzip
import struct
from pathlib import Path

DIMS = (8, 8, 8)


def nifti(values, translation=0, singular=False):
    header = bytearray(352)
    struct.pack_into("<i", header, 0, 348)
    struct.pack_into("<8h", header, 40, 3, *DIMS, 1, 1, 1, 1)
    struct.pack_into("<hh", header, 70, 2, 8)
    struct.pack_into("<8f", header, 76, 1, 2, 3, 4, 1, 1, 1, 1)
    struct.pack_into("<f", header, 108, 352)
    header[123] = 2
    struct.pack_into("<h", header, 254, 1)
    struct.pack_into("<12f", header, 280, 2, 0, 0, translation, 0, 3, 0, 0, 0, 0, 0 if singular else 4, 0)
    header[344:348] = b"n+1\0"
    return header + bytes(values)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    args.output.mkdir()
    image = [x * 8 + y * 4 + z for z in range(8) for y in range(8) for x in range(8)]
    mask = [int(2 <= x < 6 and 2 <= y < 5 and 2 <= z < 6)
            for z in range(8) for y in range(8) for x in range(8)]
    files = {"image.nii": nifti(image), "mask.nii": nifti(mask),
             "shifted_mask.nii": nifti(mask, translation=10),
             "singular_mask.nii": nifti(mask, singular=True),
             "empty_mask.nii": nifti([0] * 512),
             "invalid_mask.nii": nifti([2] * 512)}
    for name, content in files.items():
        (args.output / name).write_bytes(content)
    (args.output / "mask.nii.gz").write_bytes(gzip.compress(files["mask.nii"], mtime=0))


if __name__ == "__main__":
    main()
