import argparse
import csv
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from common_auc import partial_auc, records, write


def key(value):
    return re.sub(r'[^A-Z0-9]', '', value.upper())


def main():
    parser = argparse.ArgumentParser()
    for name in ('curves', 'metadata', 'expression', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--dose-to-um', type=float, required=True)
    parser.add_argument('--viability-to-fraction', type=float, required=True)
    args = parser.parse_args()
    if min(args.dose_to_um, args.viability_to_fraction) <= 0:
        raise ValueError('Unit conversion factors must be positive.')
    known = records(args.metadata)
    previous = {row['ModelID'] for row in records(Path('external_test/ctrp_predictions.csv'))}
    previous.update(row['model_id'] for row in records(Path('paclitaxel_auc/split.csv')))
    donors = {row['PatientID'] for row in known if row['ModelID'] in previous and row['PatientID']}
    lookup = defaultdict(dict)
    for row in known:
        for alias in ('CCLEName', 'CellLineName', 'StrippedCellLineName'):
            if row[alias]:
                lookup[key(row[alias])][row['ModelID']] = row
    with args.expression.open(newline='') as file:
        reader = csv.reader(file)
        assert next(reader)[0] in ('', 'ModelID')
        available = {row[0] for row in reader}
    by_experiment = defaultdict(lambda: defaultdict(list))
    for row in records(args.curves):
        dose = float(row['dose_native']) * args.dose_to_um
        viability = float(row['viability_native']) * args.viability_to_fraction
        if dose > 0 and math.isfinite(dose) and math.isfinite(viability):
            by_experiment[(row['experiment_id'], row['sample_label'])][dose].append(viability)
    audit, labels = [], defaultdict(list)
    for (experiment, label), values in sorted(by_experiment.items()):
        matches = lookup[key(label)]
        matched = next(iter(matches.values())) if len(matches) == 1 else None
        model = matched['ModelID'] if matched else ''
        donor = matched['PatientID'] if matched else ''
        status = ('ambiguous_or_unmatched' if not matched else
                  'overlap' if model in previous or donor in donors else
                  'donor_unknown' if not donor else 'expression_missing' if model not in available else
                  'new_with_expression')
        auc = partial_auc(values, .002, .01)
        if auc is not None and status == 'new_with_expression':
            labels[model].append(auc[0])
        audit.append(dict(experiment=experiment, sample_label=label, model_id=model, status=status,
                          min_dose_um=min(values), max_dose_um=max(values),
                          in_window=sum(.002 <= dose <= .01 for dose in values),
                          full_window=int(min(values) <= .002 and max(values) >= .01),
                          integrable=int(auc is not None)))
    args.output.mkdir()
    write(args.output / 'audit.csv', audit, list(audit[0]))
    write(args.output / 'eligible_labels.csv',
          [dict(ModelID=model, partial_auc=median(aucs), curves=len(aucs))
           for model, aucs in sorted(labels.items())], ['ModelID', 'partial_auc', 'curves'])
    counts = Counter(r['status'] for r in audit)
    summary = dict(curves=len(audit), samples=len({r['sample_label'] for r in audit}),
                   **counts, full_window=sum(r['full_window'] for r in audit),
                   integrable=sum(r['integrable'] for r in audit), eligible_models=len(labels))
    write(args.output / 'summary.csv', [summary], list(summary))
    print(summary)


if __name__ == '__main__':
    main()
