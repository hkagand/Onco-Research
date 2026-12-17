"""Screen GDSC2–CTRPv2 pairs using identities, measured dose coverage and donors."""
import argparse
import csv
import hashlib
import math
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from common_auc import records, write
from prepare_ctrp import canonical, keyed, table
from prepare_paclitaxel import records as workbook_rows
from prepare_two_drug_auc import LOWER, UPPER


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("workbook", "ctrp", "metadata", "expression", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    metadata = keyed(records(args.metadata), "ModelID")
    with args.expression.open(newline="") as file:
        reader = csv.reader(file)
        next(reader)
        expressed = {row[0] for row in reader}
    sanger, ccle, names = (defaultdict(set) for _ in range(3))
    for model, row in metadata.items():
        if row["SangerModelID"]:
            sanger[row["SangerModelID"]].add(model)
        if row["CCLEName"]:
            ccle[canonical(row["CCLEName"])].add(model)
        for column in ("CellLineName", "StrippedCellLineName"):
            if row[column]:
                names[canonical(row[column])].add(model)
    donor = {model: row["PatientID"].strip() for model, row in metadata.items()
             if model in expressed and row["PatientID"].strip()}

    compound_file = "v20.meta.per_compound.txt"
    experiment_file = "v20.meta.per_experiment.txt"
    line_file = "v20.meta.per_cell_line.txt"
    response_file = "v20.data.per_cpd_avg.txt"
    with table(args.ctrp, compound_file) as reader:
        compounds = defaultdict(set)
        for row in reader:
            compounds[canonical(row["cpd_name"])].add(row["master_cpd_id"])
    with table(args.ctrp, experiment_file) as reader:
        experiments = keyed(reader, "experiment_id", ["master_ccl_id"])
    with table(args.ctrp, line_file) as reader:
        lines = keyed(reader, "master_ccl_id", ["ccl_name", "ccle_primary_site"])
    maps = {}
    for line, row in lines.items():
        name, site = row["ccl_name"], row["ccle_primary_site"]
        candidates = ccle.get(canonical(name + site)) if name and site else None
        if not candidates and name:
            candidates = names.get(canonical(name))
        if candidates and len(candidates) == 1:
            model = next(iter(candidates))
            if model in donor:
                maps[line] = model

    gdsc_ids, display, gdsc_bounds = defaultdict(set), {}, defaultdict(set)
    for row in workbook_rows(args.workbook):
        key = canonical(row["DRUG_NAME"])
        if not key or len(compounds.get(key, ())) != 1:
            continue
        drug = row["DRUG_ID"]
        gdsc_ids[key].add(drug)
        display[key] = row["DRUG_NAME"]
        models = sanger.get(row["SANGER_MODEL_ID"], set())
        if len(models) != 1:
            continue
        model = next(iter(models))
        if model not in donor:
            continue
        try:
            lower, upper = float(row["MIN_CONC"]), float(row["MAX_CONC"])
        except ValueError:
            continue
        if math.isfinite(lower) and math.isfinite(upper) and 0 < lower <= LOWER <= UPPER <= upper:
            gdsc_bounds[key, drug].add(model)
    matched = {key: (next(iter(ids)), next(iter(compounds[key])))
               for key, ids in gdsc_ids.items() if len(ids) == 1}
    reverse = {ct: key for key, (_, ct) in matched.items()}
    exp_model = {exp: maps[record["master_ccl_id"]] for exp, record in experiments.items()
                 if record["master_ccl_id"] in maps}
    curves = defaultdict(set)
    with (args.ctrp / response_file).open(newline="") as file:
        reader = csv.reader(file, delimiter="\t")
        header = next(reader)
        e, c, d, v = (header.index(name) for name in ("experiment_id", "master_cpd_id",
                                                     "cpd_conc_umol", "cpd_expt_avg_log2"))
        for row in reader:
            if row[c] not in reverse or row[e] not in exp_model:
                continue
            try:
                dose, value = float(row[d]), float(row[v])
            except ValueError:
                continue
            if dose > 0 and math.isfinite(dose) and math.isfinite(value):
                curves[reverse[row[c]], row[e]].add(dose)
    ctrp_coverage = defaultdict(set)
    for (key, exp), doses in curves.items():
        if min(doses) <= LOWER and max(doses) >= UPPER and sum(LOWER <= d <= UPPER for d in doses) >= 2:
            ctrp_coverage[key].add(exp_model[exp])

    gdsc = {key: gdsc_bounds[key, ids[0]] for key, ids in matched.items()}
    drug_rows = [dict(drug=display[key], gdsc_id=gdsc_id, ctrp_id=ct,
                      gdsc_endpoint_lines=len(gdsc[key]), ctrp_eligible_lines=len(ctrp_coverage[key]))
                 for key, (gdsc_id, ct) in sorted(matched.items())]
    pair_rows = []
    for first, second in combinations(sorted(matched), 2):
        train = gdsc[first] & gdsc[second]
        external = ctrp_coverage[first] & ctrp_coverage[second]
        train_donors = {donor[model] for model in train}
        external_donors = {donor[model] for model in external}
        pair_rows.append(dict(drug_a=display[first], drug_b=display[second],
                              training_endpoint_lines=len(train), training_endpoint_donors=len(train_donors),
                              ctrp_eligible_lines=len(external), ctrp_eligible_donors=len(external_donors),
                              ctrp_donors_outside_candidate_training=len(external_donors - train_donors)))
    pair_rows.sort(key=lambda row: (-row["ctrp_donors_outside_candidate_training"],
                                   -row["training_endpoint_donors"], row["drug_a"], row["drug_b"]))
    args.output.mkdir()
    write(args.output / "compounds.csv", drug_rows, list(drug_rows[0]))
    write(args.output / "pairs.csv", pair_rows, list(pair_rows[0]))
    shortlist = [row for row in pair_rows
                 if row["training_endpoint_donors"] >= 100
                 and row["ctrp_donors_outside_candidate_training"] >= 186]
    write(args.output / "shortlist.csv", shortlist, list(pair_rows[0]))
    with (args.output / "source_sha256.txt").open("w") as output:
        for path in (args.workbook, args.metadata, args.expression,
                     *(args.ctrp / name for name in (compound_file, experiment_file, line_file, response_file))):
            with path.open("rb") as file:
                output.write(f"{hashlib.file_digest(file, 'sha256').hexdigest()}  {path.name}\n")


if __name__ == "__main__":
    main()
