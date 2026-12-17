"""Make a local, disposable browser test with the real app and imaging fixtures."""
import argparse
import base64
import csv
import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("brats_files", "synthetic_files", "output"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--all-cases", action="store_true")
    cli.add_argument("--offline-review", action="store_true", help="Embed the public pilot in a standalone HTML file")
    cli.add_argument("--visual-review", action="store_true", help="Add a side-by-side reviewer page")
    args = cli.parse_args()
    if args.offline_review:
        args.visual_review = True
    if args.visual_review:
        args.all_cases = True
        from PIL import Image
    args.output.mkdir()
    files = [
        (ROOT, ("research_ui.css", "research_ui.js", "case_flow.js", "evidence_flow.js",
                "binding_scenario.js", "docking/pose_viewer.js", "docking/results/pose_data.js")),
        (args.synthetic_files, ("image.nii", "shifted_mask.nii")),
    ]
    if not args.all_cases:
        files.append((args.brats_files, (
            "BraTS2021_01017_flair.nii.gz", "BraTS2021_01017_positive_labels.nii.gz",
        )))
    for folder, names in files:
        for name in names:
            target = args.output / name
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(folder / name, target)
    if args.all_cases:
        import nibabel as nib
        import numpy as np

        cases, review = [], []
        for case in ("01017", "01018", "01019"):
            stem = f"BraTS2021_{case}"
            image, labels = (args.brats_files / f"{stem}_{kind}.nii.gz" for kind in ("flair", "seg"))
            record = json.loads((ROOT / "imaging_pilot" / f"brats{case}_geometry.json").read_text())
            for path in (image, labels):
                if hashlib.sha256(path.read_bytes()).hexdigest() != record["source_files"][path.name]:
                    raise ValueError(f"Source checksum mismatch: {path.name}")
            annotation = nib.load(labels)
            mask = np.asarray(annotation.dataobj) > 0
            binary = nib.Nifti1Image(mask.astype(np.uint8), annotation.affine)
            binary.header.set_xyzt_units("mm")
            image_name, mask_name = image.name, f"{stem}_positive_labels.nii.gz"
            shutil.copyfile(image, args.output / image_name)
            nib.save(binary, args.output / mask_name)
            index = record["app"]["slice_indices"][1:]
            slices = []
            flair = np.asarray(nib.load(image).dataobj) if args.visual_review else None
            for z in index:
                bitmap = mask[:, :, z].astype(np.uint8).tobytes(order="F")
                slices.append(dict(z=z, sha256=hashlib.sha256(bitmap).hexdigest()))
                if flair is not None:
                    plane = flair[:, :, z].T.astype(float)
                    low, high = plane.min(), plane.max()
                    gray = np.rint(220 * (plane - low) / (high - low or 1))
                    rgb = np.repeat(gray[..., None], 3, axis=2)
                    selected = mask[:, :, z].T
                    rgb[selected] = 0.45 * rgb[selected] + 0.55 * np.array([35, 207, 136])
                    reference_name = f"{stem}_{z + 1}_reference.png"
                    Image.fromarray(np.rint(rgb).astype(np.uint8)).save(args.output / reference_name)
                    slices[-1].update(reference=reference_name, display=f"{z + 1}/{mask.shape[2]}",
                                      axes="".join(record["orientation"]))
                review.append(dict(case=stem, slice_display=f"{z + 1}/{mask.shape[2]}",
                                   axes="".join(record["orientation"]),
                                   reference_mask_pixels=int(mask[:, :, z].sum()),
                                   orientation_review="pending", boundary_review="pending"))
            cases.append(dict(case=stem, image=image_name, mask=mask_name,
                              volume=record["reference"]["volume_ml"],
                              extent=record["reference"]["extent_mm"], slices=slices))
        (args.output / "cases.json").write_text(json.dumps(cases) + "\n")
        with (args.output / "visual_review.csv").open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(review[0]))
            writer.writeheader()
            writer.writerows(review)
    page = (ROOT / "Onco_Research_Pilot.html").read_text()
    test = Path(__file__).with_name("browser_check_fragment.html").read_text()
    if args.all_cases:
        test = test.replace("const status=", "const allCases=true;\nconst status=", 1)
    (args.output / "test.html").write_text(page.replace("</html>", test + "</html>"))
    if args.visual_review:
        reviewer = Path(__file__).with_name("visual_review_fragment.html").read_text()
        (args.output / "inceleme.html").write_text(
            page.replace("</html>", reviewer + test + "</html>")
        )
        if args.offline_review:
            fixtures = {"image.nii", "shifted_mask.nii"}
            for case in cases:
                fixtures.update((case["image"], case["mask"]))
                for slice_record in case["slices"]:
                    name = slice_record["reference"]
                    encoded = base64.b64encode((args.output / name).read_bytes()).decode("ascii")
                    slice_record["reference"] = f"data:image/png;base64,{encoded}"
            payload = {
                name: base64.b64encode((args.output / name).read_bytes()).decode("ascii")
                for name in sorted(fixtures)
            }
            offline = "<script>const offlineCases=" + json.dumps(cases)
            offline += ";const offlineFixtures=" + json.dumps(payload) + ";</script>"
            inline = re.sub(r'<script src="([^"]+)"></script>',
                            lambda match: "<script>" + (args.output / match[1]).read_text()
                            + "</script>", page)
            inline = inline.replace('<link rel="stylesheet" href="research_ui.css">',
                                    "<style>" + (args.output / "research_ui.css").read_text() + "</style>")
            (args.output / "BraTS_Inceleme.html").write_text(
                inline.replace("</html>", offline + reviewer + test + "</html>")
            )


if __name__ == "__main__":
    main()
