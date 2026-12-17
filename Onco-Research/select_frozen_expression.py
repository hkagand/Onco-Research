import csv
import sys
from pathlib import Path

source, genes_path, output = map(Path, sys.argv[1:])
genes = genes_path.read_text().splitlines()
with source.open(newline='') as file, output.open('x', newline='') as dest:
    reader, writer = csv.reader(file), csv.writer(dest)
    header = next(reader)
    if header[0] not in ('', 'ModelID') or len(set(header)) != len(header):
        raise ValueError('Unexpected expression header')
    indices = [header.index(gene) for gene in genes]
    writer.writerow(['ModelID', *genes])
    for row in reader:
        if len(row) != len(header):
            raise ValueError(f'Incomplete expression row {reader.line_num}')
        writer.writerow([row[0], *(row[i] for i in indices)])
