"""Audits GDSC2 drug panels sharing measured concentration endpoints."""
import argparse
import csv
import math
from collections import Counter, defaultdict
from pathlib import Path

from prepare_paclitaxel import records, write_records

DOSE_WINDOW = (0.00001, 0.01)
REFERENCE_DRUG = "1080"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for item in ("workbook", "mapping", "expression", "output"):
        parser.add_argument(item, type=Path)
    args = parser.parse_args()
    with args.mapping.open(newline="") as file:
        metadata = list(csv.DictReader(file))
    counts = Counter(row["SangerModelID"] for row in metadata)
    mappings = {row["SangerModelID"]: row for row in metadata
                if row["SangerModelID"] and counts[row["SangerModelID"]] == 1}
    with args.expression.open(newline="") as file:
        reader = csv.reader(file)
        header = next(reader)
        if header[0] not in ("", "ModelID"):
            raise ValueError("Unexpected expression header")
        available = {row[0] for row in reader}
    values, names = defaultdict(lambda: defaultdict(list)), {}
    for row in records(args.workbook):
        model = mappings.get(row["SANGER_MODEL_ID"])
        if not model or model["ModelID"] not in available:
            continue
        try:
            bounds = float(row["MIN_CONC"]), float(row["MAX_CONC"])
            auc = float(row["AUC"])
        except ValueError:
            continue
        if not all(math.isclose(a, b, rel_tol=1e-6) for a, b in zip(bounds, DOSE_WINDOW)):
            continue
        if not math.isfinite(auc) or not 0 <= auc <= 1:
            continue
        names[row["DRUG_ID"]] = row["DRUG_NAME"]
        values[row["DRUG_ID"]][model["ModelID"]].append(auc)
    unique = {drug: {model: scores[0] for model, scores in data.items() if len(scores) == 1}
              for drug, data in values.items()}
    reference = set(unique[REFERENCE_DRUG])
    coverage = sorted([
        dict(drug_id=drug, drug_name=names[drug], eligible_lines=len(data),
             overlap_with_paclitaxel=len(reference.intersection(data)),
             ambiguous_repeats=sum(len(scores) > 1 for scores in values[drug].values()))
        for drug, data in unique.items()],
        key=lambda row: (-row["overlap_with_paclitaxel"], row["drug_id"]))
    args.output.mkdir()
    write_records(args.output / "coverage.csv", coverage, list(coverage[0]))
    labels = [dict(drug_id=drug, drug_name=names[drug], model_id=model,
                   auc=auc) for drug, data in sorted(unique.items())
              for model, auc in sorted(data.items()) if model in reference]
    write_records(args.output / "matching_labels.csv", labels, list(labels[0]))
    print("Dose window:", DOSE_WINDOW, "coverage:", coverage[:12])


if __name__ == "__main__":
    main()
