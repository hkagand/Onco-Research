"""Convert one research MR DICOM series and check its matched NIfTI mask."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from pydicom import dcmread
from pydicom.errors import InvalidDicomError


def validate_series(folder):
    series = set()
    instances = set()
    for path in folder.rglob("*"):
        if not path.is_file():
            continue
        try:
            header = dcmread(path, stop_before_pixels=True, specific_tags=[
                "Modality", "SeriesInstanceUID", "SOPInstanceUID",
            ])
        except InvalidDicomError:
            continue
        if header.get("Modality") == "MR":
            if not header.get("SeriesInstanceUID") or not header.get("SOPInstanceUID"):
                raise ValueError("MR instance is missing a series or instance UID")
            series.add(str(header.SeriesInstanceUID))
            instance = str(header.SOPInstanceUID)
            if instance in instances:
                raise ValueError("Duplicate MR instance in input directory")
            instances.add(instance)
    if len(series) != 1 or len(instances) < 2:
        raise ValueError("Expected one MR series with at least two DICOM instances")
    return len(instances)


def run(args):
    instance_count = validate_series(args.dicom)
    script = Path(__file__).resolve().with_name("compare_public_mri.py")
    with tempfile.TemporaryDirectory(dir=args.output.parent, prefix="dicom-pilot-") as work:
        scratch = Path(work)
        conversion = subprocess.run([str(args.converter), "-b", "n", "-z", "n", "-f", "series",
                        "-o", work, str(args.dicom)], check=True, capture_output=True, text=True)
        version = next((line.strip() for line in conversion.stdout.splitlines()
                        if "dcm2niiX version" in line), "unknown")
        images = list(scratch.glob("*.nii"))
        if len(images) != 1:
            raise ValueError("Conversion did not produce exactly one NIfTI image")
        comparison = scratch / "geometry.json"
        subprocess.run([sys.executable, str(script), str(images[0]), str(args.mask),
                        str(comparison)], cwd=script.parents[1], check=True, capture_output=True,
                       env={**os.environ, "TMPDIR": work})
        geometry = json.loads(comparison.read_text())
    geometry.pop("source_files")
    result = dict(input_kind=args.input_kind, instances=instance_count, converter=version,
                  technical_status="passed", expert_review="pending", geometry=geometry)
    with args.output.open("x", encoding="utf-8") as report:
        json.dump(result, report, indent=2)
        report.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("converter", "dicom", "mask", "output"):
        parser.add_argument(name, type=lambda value: Path(value).resolve())
    parser.add_argument("--input-kind", required=True, choices=["synthetic", "research"])
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output file")
    try:
        run(args)
    except subprocess.CalledProcessError as error:
        # The converter and inspector can include source paths in their diagnostics.
        stage = "DICOM conversion" if error.cmd[0] == str(args.converter) else "NIfTI geometry comparison"
        parser.exit(1, f"{stage} failed (exit {error.returncode}). No report was produced.\n")
    except ValueError as error:
        parser.exit(1, f"Input validation failed: {error}\n")


if __name__ == "__main__":
    main()
