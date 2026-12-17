import argparse
from collections import defaultdict
from pathlib import Path
from statistics import median

from common_auc import ctrp, records, write


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('ctrp_raw', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    original = Path('common_auc_curves')
    scope = 'training_overlap'
    candidates = {row['ModelID'] for row in records(Path('external_test/ctrp_predictions.csv'))
                  if row['test_scope'] == scope and row['expression_ok'] == 'TRUE'}
    audit = records(Path('external_test/ctrp_match_audit.csv'))
    rows = ctrp(args.ctrp_raw, audit, candidates, .002, .01)
    values = defaultdict(list)
    for model_id, _, auc, _ in rows:
        values[model_id].append(auc)
    args.output.mkdir()
    fields = ['ModelID', 'curve_id', 'partial_auc', 'observed_doses_in_window']
    write(args.output / 'bridge_curves.csv', [dict(zip(fields, row)) for row in rows], fields)
    labels = [{'ModelID': key, 'partial_auc': median(aucs), 'curves': len(aucs)}
              for key, aucs in sorted(values.items())]
    final = records(original / 'ctrp_labels.csv')
    assert not candidates.intersection(row['ModelID'] for row in final)
    write(args.output / 'bridge_labels.csv', labels, ['ModelID', 'partial_auc', 'curves'])
    print(f'{len(labels)} bridge lines, {len(final)} separate evaluation lines')


if __name__ == '__main__':
    main()
