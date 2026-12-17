import argparse
import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

from common_auc import records, write

LOWER, UPPER = .002, .01


def canonical(value):
    return re.sub('[^A-Z0-9]', '', value.upper())


def main():
    parser = argparse.ArgumentParser()
    for parameter in ('ccle', 'metadata', 'expression', 'output'):
        parser.add_argument(parameter, type=Path)
    args = parser.parse_args()
    with args.ccle.open(encoding='utf-8-sig', newline='') as file:
        response = [row for row in csv.DictReader(file)
                    if row['Compound'].strip().casefold() == 'paclitaxel']
    metadata = records(args.metadata)
    used_models = {row['model_id'] for row in records(Path('paclitaxel_auc/split.csv'))}
    used_models.update(row['ModelID'] for row in records(Path('external_test/ctrp_predictions.csv')))
    used_donors = {row['PatientID'] for row in metadata
                   if row['ModelID'] in used_models and row['PatientID']}
    by_name = defaultdict(list)
    for row in metadata:
        if row['CCLEName']:
            by_name[canonical(row['CCLEName'])].append(row)
    with args.expression.open(newline='') as file:
        reader = csv.reader(file)
        assert next(reader)[0] in ('', 'ModelID')
        expression_ids = {row[0] for row in reader}
    audited = []
    for row in response:
        name = row['CCLE Cell Line Name']
        matches = by_name[canonical(name)]
        doses = sorted(set(map(float, row['Doses (uM)'].split(','))))
        full = doses[0] <= LOWER and doses[-1] >= UPPER
        n_inside = sum(LOWER <= dose <= UPPER for dose in doses)
        matched = matches[0] if len(matches) == 1 else None
        model_id = matched['ModelID'] if matched else ''
        if not matched:
            novelty = 'mapping_missing_or_ambiguous'
        elif model_id in used_models or matched['PatientID'] in used_donors:
            novelty = 'prior_screen_overlap'
        elif not matched['PatientID']:
            novelty = 'donor_unknown'
        else:
            novelty = 'new_model_and_donor'
        has_expression = model_id in expression_ids
        audited.append(dict(ccle_name=name, model_id=model_id, novelty=novelty,
                            expression_available=int(has_expression), min_dose_um=doses[0],
                            max_dose_um=doses[-1], full_window=int(full),
                            measured_doses_in_window=n_inside,
                            eligible=int(full and n_inside >= 2 and has_expression
                                         and novelty == 'new_model_and_donor')))
    new = [row for row in audited if row['novelty'] == 'new_model_and_donor']
    summary = dict(paclitaxel_records=len(audited),
                   unambiguous_mapping=sum(bool(row['model_id']) for row in audited),
                   overlap=sum(row['novelty'] == 'prior_screen_overlap' for row in audited),
                   new_model_and_donor=len(new),
                   new_with_expression=sum(row['expression_available'] for row in new),
                   full_window=sum(row['full_window'] for row in audited),
                   eligible=sum(row['eligible'] for row in audited))
    counts = Counter((row['min_dose_um'], row['max_dose_um']) for row in audited)
    args.output.mkdir()
    write(args.output / 'audit.csv', audited, list(audited[0]))
    write(args.output / 'summary.csv', [summary], list(summary))
    print(summary)
    print('Dose range counts:', counts)


if __name__ == '__main__':
    main()
