"""Evaluate frozen GDSC2 predictions and frozen CTRPv2 offsets on new PRISM donors."""
import argparse
import csv
import subprocess
import sys
from pathlib import Path

import joblib
import numpy as np

from common_auc import records, write
from prepare_two_drug_auc import DRUGS


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("audit", "expression", "model", "parameters", "output"):
        cli.add_argument(name, type=Path)
    args = cli.parse_args()
    meta = [row for row in records(args.audit / "cohort.csv") if row["status"] == "new_donor"]
    ids = sorted({row["model_id"] for row in meta})
    model = joblib.load(args.model)
    labels = {(row["model_id"], row["drug_id"]): row["auc"]
              for row in records(args.audit / "eligible_labels.csv")}
    offsets = {row["drug_id"]: float(row["offset"]) for row in records(args.parameters)}
    features = {}
    with args.expression.open(newline="") as file:
        reader = csv.reader(file)
        header = {name: i for i, name in enumerate(next(reader))}
        columns = [header[gene] for gene in model["genes"]]
        included = set(ids)
        for row in reader:
            if row[0] in included:
                features[row[0]] = [float(row[col]) for col in columns]
    x = model["scaler"].transform(np.array([features[line] for line in ids]))
    predictions = {key: value.predict(x) for key, value in model["models"].items()}
    predictions["drug_mean"] = np.broadcast_to(model["baseline"], (len(ids), len(DRUGS)))
    assert tuple(DRUGS) == tuple(model["drugs"])
    result = []
    for i, line in enumerate(ids):
        for j, drug in enumerate(DRUGS):
            row = dict(model_id=line, drug_id=drug, observed_auc=labels[line, drug])
            for name, matrix in predictions.items():
                row[name] = matrix[i, j]
                row[name + "_offset"] = matrix[i, j] + offsets[drug]
            result.append(row)
    args.output.mkdir()
    write(args.output / "predictions.csv", result, list(result[0]))
    write(args.output / "cohort.csv", [dict(row, status="external") for row in meta], list(meta[0]))
    audit = Path(__file__).with_name("audit_two_drug_discrimination.py")
    subprocess.run([sys.executable, str(audit), str(args.output / "predictions.csv"),
                    str(args.output / "cohort.csv"), str(args.output / "frozen_offset")], check=True)


if __name__ == "__main__":
    main()
