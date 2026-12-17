"""Count both measured AUC ordering classes on pair-specific, disjoint donors."""
import argparse
from collections import Counter
from pathlib import Path

from common_auc import records, write


def labels_from(path):
    rows = records(path)
    labels = {(row["drug_id"], row["model_id"]): float(row["auc"]) for row in rows}
    if len(labels) != len(rows):
        raise ValueError("Duplicated model/drug label")
    return labels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("labels", "map", "metadata", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("prior_cohorts", nargs="+", type=Path)
    args = parser.parse_args()
    patient = {row["ModelID"]: row["PatientID"].strip() for row in records(args.metadata)}
    prior = {row["donor_id"] for path in args.prior_cohorts for row in records(path) if row["donor_id"]}
    anchor, *alternatives = records(args.map)
    gdsc = labels_from(args.labels / "GDSC2_labels.csv")
    ctrp = labels_from(args.labels / "CTRPv2_labels.csv")

    def paired(lines, first, second):
        return {model for drug, model in lines
                if drug == first and (second, model) in lines and patient[model]}

    def representative(lines):
        by_donor = {}
        for model in sorted(lines):
            by_donor.setdefault(patient[model], model)
        return by_donor

    summary, pairs = [], []
    for alternative in alternatives:
        first, second = anchor["gdsc_id"], alternative["gdsc_id"]
        train = representative(paired(gdsc, first, second))
        test = representative(model for model in paired(ctrp, first, second) if patient[model] not in train)
        test_scope = "CTRPv2_outside_training" if train else "CTRPv2_coverage_only"
        scopes = (("GDSC2_training", train, gdsc), (test_scope, test, ctrp),
                  ("CTRPv2_outside_all_previous", {d: m for d, m in test.items() if d not in prior}, ctrp))
        for scope, group, labels in scopes:
            counts = Counter()
            for donor, model in group.items():
                a, b = labels[first, model], labels[second, model]
                order = "anchor" if a < b else "alternative" if b < a else "tie"
                counts[order] += 1
                pairs.append(dict(alternative=alternative["drug"], scope=scope, donor_id=donor,
                                  model_id=model, auc_anchor=a, auc_alternative=b, lower_auc=order))
            summary.append(dict(anchor=anchor["drug"], alternative=alternative["drug"], scope=scope,
                                donors=len(group), anchor_lower=counts["anchor"],
                                alternative_lower=counts["alternative"], ties=counts["tie"],
                                both_classes_ge_93=int(min(counts["anchor"], counts["alternative"]) >= 93)))
    write(args.output / "class_counts.csv", summary, list(summary[0]))
    write(args.output / "paired_labels.csv", pairs, list(pairs[0]))


if __name__ == "__main__":
    main()
