import argparse
import csv
import io
import math
from bisect import bisect_left
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path
from statistics import mean, median
from zipfile import ZipFile


@contextmanager
def gdsc_rows(path):
    if path.suffix == '.zip':
        with ZipFile(path) as archive:
            files = [name for name in archive.namelist() if name.lower().endswith('.csv')]
            if len(files) != 1:
                raise ValueError(f'Expected one raw CSV in archive: {files}')
            with io.TextIOWrapper(archive.open(files[0]), encoding='utf-8-sig', newline='') as file:
                yield csv.reader(file)
    else:
        with path.open(encoding='utf-8-sig', newline='') as file:
            yield csv.reader(file)


def records(path):
    with path.open(newline='') as file:
        return list(csv.DictReader(file))


def write(path, rows, fields):
    with path.open('w', newline='') as file:
        writer = csv.DictWriter(file, fields)
        writer.writeheader()
        writer.writerows(rows)


def partial_auc(dose_values, lower, upper):
    doses = sorted(dose_values)
    inside = [dose for dose in doses if lower <= dose <= upper]
    if not doses or len(inside) < 2 or doses[0] > lower or doses[-1] < upper:
        return None
    log_doses = [math.log(dose) for dose in doses]
    values = [mean(dose_values[dose]) for dose in doses]

    def interpolate(dose):
        x = math.log(dose)
        index = bisect_left(log_doses, x)
        if log_doses[index] == x:
            return values[index]
        fraction = (x - log_doses[index - 1]) / (log_doses[index] - log_doses[index - 1])
        return values[index - 1] + fraction * (values[index] - values[index - 1])

    grid = [lower, *(dose for dose in inside if lower < dose < upper), upper]
    total = sum(math.log(b / a) * (interpolate(a) + interpolate(b)) / 2
                for a, b in zip(grid, grid[1:]))
    return total / math.log(upper / lower), len(inside)


def gdsc(path, metadata, training, lower, upper, drug_id="1080"):
    by_sanger = {row['SangerModelID']: row['ModelID'] for row in metadata
                 if row['ModelID'] in training and row['SangerModelID']}
    by_cosmic = defaultdict(set)
    for row in metadata:
        if row['COSMICID']:
            by_cosmic[row['COSMICID']].add(row['ModelID'])
    plate_drug = defaultdict(dict)
    controls = defaultdict(lambda: defaultdict(dict))
    with gdsc_rows(path) as reader:
        names = {name: i for i, name in enumerate(next(reader))}
        treatment_plates = {row[names['BARCODE']] for row in reader
                            if row[names['DRUG_ID']] == drug_id and row[names['TAG']].endswith('-S')}
    with gdsc_rows(path) as reader:
        names = {name: i for i, name in enumerate(next(reader))}
        print('GDSC2 raw columns:', ', '.join(names), flush=True)
        for row in reader:
            tag = row[names['TAG']]
            drug = row[names['DRUG_ID']]
            if tag not in {'B', 'NC-1'} and (drug != drug_id or not tag.endswith('-S')):
                continue
            barcode = row[names['BARCODE']]
            if barcode not in treatment_plates:
                continue
            position = row[names['POSITION']]
            try:
                intensity = float(row[names['INTENSITY']])
                if not math.isfinite(intensity):
                    continue
                if tag in {'B', 'NC-1'}:
                    controls[barcode][tag][position] = intensity
                    continue
                cosmic = row[names['COSMIC_ID']]
                sanger = row[names['SANGER_MODEL_ID']] if 'SANGER_MODEL_ID' in names else ''
                model = by_sanger.get(sanger)
                if not model and len(by_cosmic[cosmic]) == 1:
                    model = next(iter(by_cosmic[cosmic]))
                dose = float(row[names['CONC']])
                if model in training and dose > 0 and math.isfinite(dose):
                    plate_drug[(model, barcode)][position] = (dose, intensity)
            except ValueError:
                continue
    curves = []
    errors = Counter()
    dose_grids = Counter()
    for plate, wells in plate_drug.items():
        doses = sorted({dose for dose, _ in wells.values()})
        dose_grids[tuple(doses)] += 1
        blank = controls[plate[1]]['B']
        vehicle = controls[plate[1]]['NC-1']
        if not blank or not vehicle:
            errors['missing_controls'] += 1
            continue
        bg = mean(blank.values())
        denominator = mean(vehicle.values()) - bg
        if denominator <= 0:
            errors['nonpositive_control_difference'] += 1
            continue
        values = defaultdict(list)
        for dose, intensity in wells.values():
            values[dose].append((intensity - bg) / denominator)
        result = partial_auc(values, lower, upper)
        if result is None:
            errors['insufficient_dose_coverage'] += 1
            continue
        auc, n = result
        curves.append((plate[0], plate[1], auc, n))
    print('GDSC plates:', len(plate_drug), 'eligible:', len(curves), 'excluded:', dict(errors), flush=True)
    print('GDSC leading dose grids:', dose_grids.most_common(5), flush=True)
    return curves


def ctrp(raw, audit, testing, lower, upper):
    mapping = {row['experiment_id']: row['model_id'] for row in audit
               if row['status'] == 'matched' and row['model_id'] in testing}
    curves = defaultdict(lambda: defaultdict(list))
    with raw.open(newline='') as file:
        reader = csv.reader(file, delimiter='\t')
        names = {name: i for i, name in enumerate(next(reader))}
        for row in reader:
            experiment = row[names['experiment_id']]
            if row[names['master_cpd_id']] != '26956' or experiment not in mapping:
                continue
            try:
                value = 2 ** float(row[names['cpd_expt_avg_log2']])
                dose = float(row[names['cpd_conc_umol']])
            except (ValueError, OverflowError):
                continue
            if dose > 0 and math.isfinite(dose) and math.isfinite(value):
                curves[experiment][dose].append(value)
    eligible = []
    for experiment, values in curves.items():
        result = partial_auc(values, lower, upper)
        if result is not None:
            auc, n = result
            eligible.append((mapping[experiment], experiment, auc, n))
    print('CTRP curves:', len(curves), 'eligible:', len(eligible), flush=True)
    return eligible


def main():
    parser = argparse.ArgumentParser()
    for name in ('gdsc_raw', 'ctrp_raw', 'metadata', 'training_split', 'ctrp_audit', 'ctrp_predictions', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--lower', type=float, default=.002)
    parser.add_argument('--upper', type=float, default=.01)
    args = parser.parse_args()
    if not 0 < args.lower < args.upper:
        raise ValueError('Invalid dose window')
    training = {row['model_id'] for row in records(args.training_split)}
    testing = {row['ModelID'] for row in records(args.ctrp_predictions)
               if row['expression_ok'] == 'TRUE' and row['test_scope'] == 'new_donor_and_line'}
    args.output.mkdir()
    gdsc_curves = gdsc(args.gdsc_raw, records(args.metadata), training, args.lower, args.upper)
    ctrp_curves = ctrp(args.ctrp_raw, records(args.ctrp_audit), testing, args.lower, args.upper)
    fields = ['ModelID', 'curve_id', 'partial_auc', 'observed_doses_in_window']
    for name, curves in [('gdsc', gdsc_curves), ('ctrp', ctrp_curves)]:
        write(args.output / f'{name}_curves.csv', [dict(zip(fields, row)) for row in curves], fields)
        by_line = defaultdict(list)
        for model, _, auc, _ in curves:
            by_line[model].append(auc)
        rows = [dict(ModelID=model, partial_auc=median(values), curves=len(values))
                for model, values in sorted(by_line.items())]
        write(args.output / f'{name}_labels.csv', rows, ['ModelID', 'partial_auc', 'curves'])
        print(name, len(rows), 'cell lines', flush=True)
    (args.output / 'window.txt').write_text(f'{args.lower:g},{args.upper:g} µM\n')


if __name__ == '__main__':
    main()
