import csv
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from prepare_expression import prepare_expression

NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'


def records(workbook):
    with ZipFile(workbook) as archive, archive.open('xl/worksheets/sheet1.xml') as sheet:
        shared = []
        if 'xl/sharedStrings.xml' in archive.namelist():
            shared = [''.join(node.itertext()) for node in
                      ElementTree.fromstring(archive.read('xl/sharedStrings.xml'))]
        header = None
        for event, node in ElementTree.iterparse(sheet, events=('start', 'end')):
            if event == 'start' and node.tag == NS + 'sheetData':
                sheet_data = node
            if event != 'end' or node.tag != NS + 'row':
                continue
            cells = {}
            for cell in node:
                column = ''.join(filter(str.isalpha, cell.attrib['r']))
                value = cell.findtext(NS + 'v', '')
                if cell.get('t') == 'inlineStr':
                    inline = cell.find(NS + 'is')
                    value = ''.join(inline.itertext()) if inline is not None else ''
                elif cell.get('t') == 's':
                    value = shared[int(value)]
                cells[column] = value
            if header is None:
                header = {name: column for column, name in cells.items()}
            else:
                yield {name: cells.get(column, '') for name, column in header.items()}
            sheet_data.remove(node)


def write_records(path, rows, fields):
    with path.open('w') as file:
        writer = csv.DictWriter(file, fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def main():
    workbook, model_csv, expression_csv, out = map(Path, sys.argv[1:])
    out.mkdir()
    rows = [row for row in records(workbook) if row['DRUG_ID'] == '1080'
            and float(row['MIN_CONC']) == 0.00001 and float(row['MAX_CONC']) == 0.01]
    with model_csv.open() as file:
        metadata = list(csv.DictReader(file))
    counts = Counter(row['SangerModelID'] for row in metadata)
    ids = {row['SANGER_MODEL_ID'] for row in rows}
    mapped = [row for row in metadata
              if row['SangerModelID'] in ids and counts[row['SangerModelID']] == 1]
    response, models = out / 'response.csv', out / 'model_mapping.csv'
    write_records(response, rows, list(rows[0]))
    write_records(models, mapped, ['ModelID', 'SangerModelID', 'PatientID', 'OncotreeLineage'])
    print(f'{len(rows)} GDSC2 records and {len(mapped)} unambiguous DepMap mappings')
    prepare_expression(expression_csv, response, models, out / 'expression.csv')


if __name__ == '__main__':
    main()
