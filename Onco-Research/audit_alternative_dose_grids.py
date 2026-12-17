"""Check exact measured GDSC2 grid coverage without computing responses."""
import argparse
import math
from collections import Counter, defaultdict
from pathlib import Path

from common_auc import gdsc_rows, records, write
from prepare_two_drug_auc import LOWER, UPPER

WINDOWS = ((LOWER, UPPER), (.002, .02), (.001, .02), (.001, .04))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("gdsc_raw", "drug_map", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    names = {r["gdsc_id"]: r["drug"] for r in records(args.drug_map)}
    doses = defaultdict(set)
    with gdsc_rows(args.gdsc_raw) as reader:
        columns = next(reader)
        drug, tag, plate, conc, intensity = (columns.index(c) for c in
                                             ("DRUG_ID", "TAG", "BARCODE", "CONC", "INTENSITY"))
        for row in reader:
            if row[drug] not in names or not row[tag].endswith("-S"):
                continue
            try:
                concentration, value = float(row[conc]), float(row[intensity])
            except ValueError:
                continue
            if math.isfinite(concentration) and concentration > 0 and math.isfinite(value):
                doses[row[drug], row[plate]].add(concentration)
    grids = Counter((drug, tuple(sorted(values))) for (drug, _), values in doses.items())
    rows = []
    for drug, name in names.items():
        relevant = [(grid, count) for (key, grid), count in grids.items() if key == drug]
        for low, high in WINDOWS:
            brackets = [(grid, count) for grid, count in relevant if grid[0] <= low and grid[-1] >= high]
            complete = [(grid, count) for grid, count in brackets if sum(low <= d <= high for d in grid) >= 2]
            rows.append(dict(drug=name, gdsc_id=drug, lower_um=low, upper_um=high,
                             plate_grids=sum(count for _, count in relevant),
                             bracketed=sum(count for _, count in brackets),
                             two_inside_and_bracketed=sum(count for _, count in complete)))
    write(args.output, rows, list(rows[0]))


if __name__ == "__main__":
    main()
