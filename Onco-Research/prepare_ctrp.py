import csv
import io
import math
import re
import sys
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path
from statistics import median
from zipfile import ZipFile

from prepare_expression import prepare_expression


def canonical(value):
    return re.sub(r'[^a-z0-9]', '', (value or '').lower())


@contextmanager
def table(source, name):
    if source.is_dir():
        paths = list(source.rglob(name))
        if len(paths) != 1:
            raise ValueError(f'Expected one {name}, found {len(paths)}')
        with paths[0].open(encoding='utf-8-sig', newline='') as file:
            yield csv.DictReader(file, delimiter='\t')
    else:
        with ZipFile(source) as archive:
            entries = [entry for entry in archive.namelist() if Path(entry).name == name]
            if len(entries) != 1:
                raise ValueError(f'Expected one {name}, found {len(entries)}')
            with io.TextIOWrapper(archive.open(entries[0]), encoding='utf-8-sig', newline='') as file:
                yield csv.DictReader(file, delimiter='\t')


def keyed(reader, key, columns=None):
    result = {}
    for row in reader:
        value = row[key]
        if columns is not None:
            row = {column: row[column] for column in columns}
        if value in result and result[value] != row:
            raise ValueError(f'Conflicting metadata for {key}={value}')
        result[value] = row
    return result


def write(path, rows, fields):
    with path.open('w', newline='') as file:
        writer = csv.DictWriter(file, fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    source, metadata_path, expression_path, output = map(Path, sys.argv[1:])
    output.mkdir()
    with metadata_path.open(newline='') as file:
        metadata = keyed(csv.DictReader(file), 'ModelID')
    by_ccle = defaultdict(set)
    by_name = defaultdict(set)
    for key, row in metadata.items():
        if canonical(row['CCLEName']):
            by_ccle[canonical(row['CCLEName'])].add(key)
        for label in ('CellLineName', 'StrippedCellLineName'):
            if canonical(row[label]):
                by_name[canonical(row[label])].add(key)
    with table(source, 'v20.meta.per_compound.txt') as reader:
        compounds = {r['master_cpd_id'] for r in reader if canonical(r['cpd_name']) == 'paclitaxel'}
    if not compounds:
        raise ValueError('Paclitaxel is absent from CTRPv2 compound metadata.')
    with table(source, 'v20.meta.per_experiment.txt') as reader:
        experiments = keyed(reader, 'experiment_id', ['master_ccl_id'])
    with table(source, 'v20.meta.per_cell_line.txt') as reader:
        lines = keyed(reader, 'master_ccl_id', ['ccl_name', 'ccle_primary_site'])
    by_model = defaultdict(list)
    audit = []
    with table(source, 'v20.data.curves_post_qc.txt') as reader:
        for row in reader:
            if row['master_cpd_id'] not in compounds:
                continue
            experiment_id = row['experiment_id']
            line = lines[experiments[experiment_id]['master_ccl_id']]
            name = line['ccl_name']
            site = line.get('ccle_primary_site', '')
            matches = by_ccle.get(canonical(name + site)) if site else None
            rule = 'ccle_name_with_site'
            if not matches:
                matches = by_name.get(canonical(name), set())
                rule = 'unique_normalized_cell_line_name'
            model = next(iter(matches)) if len(matches) == 1 else ''
            try:
                count = float(row['conc_pts_fit'])
                auc = float(row['area_under_curve']) / count if count > 0 else math.nan
            except ValueError:
                auc = math.nan
            status = 'matched' if model and math.isfinite(auc) else 'unusable'
            audit.append(dict(experiment_id=experiment_id, cell_line=name, model_id=model,
                              match_rule=rule, match_candidates=len(matches), status=status))
            if status == 'matched':
                by_model[model].append(auc)
    write(output/'ctrp_match_audit.csv', audit,
          ['experiment_id', 'cell_line', 'model_id', 'match_rule', 'match_candidates', 'status'])
    if not by_model:
        raise ValueError('No eligible CTRP responses mapped to DepMap.')
    rows = []
    for model, values in sorted(by_model.items()):
        row = metadata[model]
        rows.append(dict(ModelID=model, PatientID=row['PatientID'],
                         OncotreeLineage=row['OncotreeLineage'],
                         AUC=median(values), experiments=len(values)))
    labels = output/'ctrp_auc.csv'
    write(labels, rows, list(rows[0]))
    # Reuse the same original DepMap expression matrix and extract only CTRP lines.
    keys = output/'expression_keys.csv'
    write(keys, [dict(ModelID=model, SangerModelID=model) for model in by_model],
          ['ModelID', 'SangerModelID'])
    keys_response = output/'expression_response_keys.csv'
    write(keys_response, [dict(SANGER_MODEL_ID=model) for model in by_model], ['SANGER_MODEL_ID'])
    prepare_expression(expression_path, keys_response, keys, output/'ctrp_expression.csv')
    print(f'CTRP paclitaxel compound IDs: {sorted(compounds)}, mapped cell lines: {len(rows)}')


if __name__ == '__main__':
    main()
