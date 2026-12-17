"""Check fixed CTRPv2 offsets on same-line GDSC2 to PRISM measurements."""
import argparse
from pathlib import Path
from statistics import mean, median

from common_auc import records, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("audit", "gdsc", "offsets", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    gdsc = {(r["model_id"], r["drug_id"]): float(r["auc"]) for r in records(args.gdsc)}
    prism = {(r["model_id"], r["drug_id"]): float(r["auc"])
             for r in records(args.audit / "eligible_labels.csv")}
    offsets = {r["drug_id"]: float(r["offset"]) for r in records(args.offsets)}
    cohort = records(args.audit / "cohort.csv")
    by_donor, new = {}, set()
    for row in sorted(cohort, key=lambda r: r["model_id"]):
        model, donor, status = row["model_id"], row["donor_id"], row["status"]
        if status == "new_donor":
            new.add(donor)
        if status == "gdsc_training_donor" and all((model, d) in gdsc and (model, d) in prism for d in offsets):
            by_donor.setdefault(donor, model)
    if not by_donor or new & by_donor.keys():
        raise ValueError("Invalid same-line measurement diagnostic cohort")
    results = []
    for drug, offset in offsets.items():
        change = [prism[model, drug] - gdsc[model, drug] for model in by_donor.values()]
        results.append(dict(drug_id=drug, matched_donors=len(change), ctrpv2_offset=offset,
                            prism_median_shift=median(change),
                            raw_measurement_mae=mean(abs(delta) for delta in change),
                            adjusted_measurement_mae=mean(abs(delta - offset) for delta in change)))
    write(args.output, results, list(results[0]))


if __name__ == "__main__":
    main()
