"""Build paired common-window labels from existing GDSC2 and CTRPv2 assays."""
import argparse
import csv
import math
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import median

from common_auc import gdsc, partial_auc, records, write
from prepare_ctrp import canonical, keyed, table

DRUGS = {"1080": "26956", "1494": "375637"}
LOWER, UPPER = 0.002, 0.01


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("gdsc_raw", "ctrp", "metadata", "expression", "training_split", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--drug-map", type=Path,
                        help="CSV with gdsc_id and ctrp_id columns; defaults to the original pair")
    parser.add_argument("--lower", type=float, default=LOWER)
    parser.add_argument("--upper", type=float, default=UPPER)
    args = parser.parse_args()
    if not (math.isfinite(args.lower) and math.isfinite(args.upper) and 0 < args.lower < args.upper):
        parser.error("Expected finite positive bounds with lower < upper")
    drugs = DRUGS
    if args.drug_map:
        rows = records(args.drug_map)
        drugs = {row["gdsc_id"]: row["ctrp_id"] for row in rows}
        if not drugs or len(rows) != len(drugs) or len(set(drugs.values())) != len(drugs):
            raise ValueError("Expected a one-to-one compound map")
    metadata = {row["ModelID"]: row for row in records(args.metadata)}
    with args.expression.open(newline="") as file:
        reader = csv.reader(file)
        next(reader)
        expression = {row[0] for row in reader}
    training = {row["model_id"] for row in records(args.training_split)} & expression
    by_ccle, by_name = defaultdict(set), defaultdict(set)
    for model, row in metadata.items():
        by_ccle[canonical(row["CCLEName"])].add(model)
        for key in ("CellLineName", "StrippedCellLineName"):
            by_name[canonical(row[key])].add(model)
    with table(args.ctrp, "v20.meta.per_cell_line.txt") as reader:
        lines = keyed(reader, "master_ccl_id", ["ccl_name", "ccle_primary_site"])
    with table(args.ctrp, "v20.meta.per_experiment.txt") as reader:
        experiments = keyed(reader, "experiment_id", ["master_ccl_id"])
    mapping = {}
    for ccl_id, line in lines.items():
        name, site = line["ccl_name"], line["ccle_primary_site"]
        matches = by_ccle.get(canonical(name + site)) if name and site else None
        if not matches and name:
            matches = by_name.get(canonical(name))
        if matches and len(matches) == 1:
            mapping[ccl_id] = next(iter(matches))

    args.output.mkdir()
    with ProcessPoolExecutor(max_workers=2) as pool:
        futures = {drug: pool.submit(gdsc, args.gdsc_raw, list(metadata.values()),
                                    training, args.lower, args.upper, drug) for drug in drugs}
        curves = defaultdict(lambda: defaultdict(list))
        reverse = {ctrp: gdsc_id for gdsc_id, ctrp in drugs.items()}
        with (args.ctrp / "v20.data.per_cpd_avg.txt").open(newline="") as file:
            reader = csv.reader(file, delimiter="\t")
            header = next(reader)
            e, c, d, v = (header.index(name) for name in ("experiment_id", "master_cpd_id",
                                                         "cpd_conc_umol", "cpd_expt_avg_log2"))
            for row in reader:
                if row[c] not in reverse:
                    continue
                try:
                    dose, viability = float(row[d]), 2 ** float(row[v])
                except (ValueError, OverflowError):
                    continue
                if dose > 0 and math.isfinite(dose) and math.isfinite(viability):
                    curves[reverse[row[c]], row[e]][dose].append(viability)

        audit = Counter()
        labels = defaultdict(list)
        for (drug, experiment), doses in curves.items():
            result = partial_auc(doses, args.lower, args.upper)
            if result is None:
                continue
            ccl = experiments[experiment]["master_ccl_id"]
            model = mapping.get(ccl)
            status = "eligible" if model in expression else "no_expression" if model else "unmatched"
            audit[drug, status] += 1
            if status == "eligible":
                labels["CTRPv2"].append((drug, model, experiment, *result))
        for drug, future in futures.items():
            labels["GDSC2"].extend((drug, *curve) for curve in future.result())

    for source, results in labels.items():
        fields = ("drug_id", "model_id", "curve_id", "auc", "observed_doses")
        write(args.output / f"{source}_curves.csv", [dict(zip(fields, row)) for row in sorted(results)], fields)
        combined = defaultdict(list)
        for drug, model, _, auc, _ in results:
            combined[drug, model].append(auc)
        result = [dict(drug_id=drug, model_id=model, auc=median(values), curves=len(values))
                  for (drug, model), values in sorted(combined.items())]
        write(args.output / f"{source}_labels.csv", result, ("drug_id", "model_id", "auc", "curves"))
    write(args.output / "ctrp_mapping.csv",
          [dict(drug_id=drug, status=status, curves=count) for (drug, status), count in sorted(audit.items())],
          ("drug_id", "status", "curves"))


if __name__ == "__main__":
    main()
