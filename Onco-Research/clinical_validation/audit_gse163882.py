"""Audit the public GSE163882 pretreatment RNA-seq and response join."""
import argparse
from collections import Counter
import csv
import gzip
import hashlib
import json
from pathlib import Path

RECEPTORS = ("estrogen receptor status", "progesterone receptor status", "her2 receptor status")
RESPONSE = "response to nac"


def load_sample_metadata(metadata):
    fields = {}
    with gzip.open(metadata, "rt", newline="") as file:
        for row in csv.reader(file, delimiter="\t"):
            if not row:
                continue
            key, *values = row
            if key in ("!Sample_title", "!Sample_geo_accession"):
                fields[key] = values
            if key == "!Sample_characteristics_ch1":
                parts = [value.split(": ", 1) for value in values]
                names = {name for name, _ in parts}
                if len(names) != 1 or next(iter(names)) in fields:
                    raise ValueError("Unexpected GEO characteristic")
                fields[names.pop()] = [value for _, value in parts]

    ids = [title.split(":", 1)[0].strip() for title in fields["!Sample_title"]]
    if len(set(ids)) != len(ids) or len(set(fields["!Sample_geo_accession"])) != len(ids):
        raise ValueError("Repeated GEO sample identifiers")
    for name, values in fields.items():
        if len(values) != len(ids):
            raise ValueError(f"Unexpected metadata length in {name}")
    return ids, fields


def audit(metadata, expression):
    ids, fields = load_sample_metadata(metadata)
    with gzip.open(expression, "rt", newline="") as file:
        reader = csv.reader(file)
        header = next(reader)
        columns = [name for name in header[1:] if name != "annotation"]
        if set(ids) != set(columns) or len(set(columns)) != len(columns):
            raise ValueError("Expression and metadata sample IDs do not match one-to-one")
        feature_count = 0
        for row in reader:
            if len(row) != len(header):
                raise ValueError("Expression row has the wrong number of fields")
            feature_count += 1

    outcomes = Counter(fields[RESPONSE])
    if not set(outcomes) <= {"pCR", "RD"}:
        raise ValueError("Unexpected response label")
    triple_negative = Counter(fields[RESPONSE][index] for index in range(len(ids))
                              if all(fields[receptor][index] == "N" for receptor in RECEPTORS))
    return {
        "accession": "GSE163882",
        "paired_samples": len(ids),
        "expression_rows": feature_count,
        "response_counts": dict(outcomes),
        "triple_negative_response_counts": dict(triple_negative),
        "structured_sample_characteristics": sorted(key for key in fields if not key.startswith("!")),
        "sha256": {role: hashlib.sha256(path.read_bytes()).hexdigest()
                   for role, path in (("metadata", metadata), ("expression", expression))},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("expression", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.metadata, args.expression), indent=2))
