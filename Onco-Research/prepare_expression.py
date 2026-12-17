import csv
import sys
from pathlib import Path

def prepare_expression(source, response, metadata, output):
    with response.open() as file:
        sanger_ids = {row['SANGER_MODEL_ID'] for row in csv.DictReader(file)}
    with metadata.open() as file:
        model_ids = {row['ModelID'] for row in csv.DictReader(file)
                     if row['SangerModelID'] in sanger_ids}

    matched = set()
    with source.open() as file, output.with_suffix('.tmp').open('w') as dest:
        reader, writer = csv.reader(file), csv.writer(dest)
        header = next(reader)
        if header[0] not in ('', 'ModelID') or len(set(header[1:])) != len(header) - 1:
            raise ValueError('Unexpected expression header')
        writer.writerow(['ModelID', *header[1:]])
        for row in reader:
            if len(row) != len(header):
                raise ValueError(f'Incomplete expression row {reader.line_num}')
            if row[0] in model_ids:
                if row[0] in matched:
                    raise ValueError(f'Duplicate expression model {row[0]}')
                matched.add(row[0])
                writer.writerow(row)
    output.with_suffix('.tmp').replace(output)
    print(f'{len(matched)} expression matches of {len(model_ids)} mapped models; {len(header)-1} genes')


if __name__ == "__main__":
    prepare_expression(*map(Path, sys.argv[1:]))
