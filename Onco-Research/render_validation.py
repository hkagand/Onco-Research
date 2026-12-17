import argparse
import csv
from collections import defaultdict
from html import escape
from pathlib import Path
from statistics import mean


def load(root, filename):
    with (root / filename).open() as file:
        return list(csv.DictReader(file))


def table(headings, rows):
    header = ''.join(f'<th scope="col">{escape(str(value))}</th>' for value in headings)
    body = ''.join('<tr>' + ''.join(f'<td>{escape(str(value))}</td>' for value in row)
                   + '</tr>' for row in rows)
    return f'<table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table>'


def metric(rows, name):
    values = [float(row[name]) for row in rows if row[name] != 'NA']
    return f'{mean(values):.4f}' if values else '—'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('results', nargs='?', type=Path, default=Path('validation'))
    root = parser.parse_args().results
    metrics = load(root, 'repeated_metrics.csv')
    coverage = load(root, 'coverage_by_cancer.csv')
    grouped = defaultdict(list)
    for row in metrics:
        grouped[row['model']].append(row)
    labels = {'mean': 'Genel ortalama', 'lineage_only': 'Doku kökeni',
              'ridge': 'RNA-seq · ridge', 'mlp': 'RNA-seq · sinir ağı',
              'lineage_ridge': 'Doku + RNA-seq · ridge',
              'lineage_mlp': 'Doku + RNA-seq · sinir ağı'}
    summary = [(label, *(('—' if model == 'mean' and key == 'spearman' else metric(grouped[model], key))
                         for key in ('mae', 'rmse', 'spearman')))
               for model, label in labels.items()]
    base = {r['repeat_id']: float(r['mae']) for r in grouped['lineage_only']}
    differences = []
    for model in ('lineage_ridge', 'lineage_mlp'):
        deltas = [float(r['mae']) - base[r['repeat_id']] for r in grouped[model]]
        differences.append((labels[model], f'{mean(deltas):+.4f}',
                            f'{min(deltas):+.4f} / {max(deltas):+.4f}',
                            f'{sum(delta < 0 for delta in deltas)} / {len(deltas)}'))
    coverage_rows = [(r['cancer_type'], r['total'], r['matched'], r['expression_missing'],
                      r['mapping_missing_or_ambiguous'], f"{float(r['match_fraction']):.0%}")
                     for r in coverage]
    subgroups = defaultdict(lambda: defaultdict(list))
    for row in load(root, 'lineage_metrics.csv'):
        subgroups[row['lineage']][row['model']].append(row)
    subgroup_models = ('lineage_only', 'ridge', 'mlp', 'lineage_ridge', 'lineage_mlp')
    subgroup_rows = [(name, models['lineage_only'][0]['n'],
                      *(metric(models[m], 'mae') for m in subgroup_models))
                     for name, models in sorted(subgroups.items(),
                                                key=lambda item: -int(item[1]['lineage_only'][0]['n']))]
    body = ('<section id="validation"><h2>Paklitaksel · tekrarlı doğrulama</h2>'
            '<p>472 hücre hattı · 3 tekrar × 5 donör gruplu kat · ana hedef AUC</p>'
            '<p>Her tekrar her hücre hattı için bir test tahmini içerir. Gen seçimi, '
            'ölçekleme ve model seçimi her dış test katından ayrı yürütüldü.</p>'
            '<h3>Model performansı</h3>')
    body += table(('Model', 'MAE ↓', 'RMSE ↓', 'Spearman ↑'), summary)
    body += '<p>Genel ortalama kat içinde sabit olduğundan Spearman gösterilmez.</p>'
    body += '<h3>Doku kökenine ek katkı</h3>'
    body += table(('Model', 'Ortalama MAE farkı', 'Tekrar aralığı (min / maks)',
                   'Daha düşük MAE elde edilen tekrar'), differences)
    body += ('<p>Negatif fark RNA-seq eklenen model lehinedir. Tekrarlar aynı kohortu '
             'kullanır. Min / maks değerleri tekrarlar arasındaki değişimi gösterir.</p>'
             '<details><summary>Doku kökenine göre test hatası</summary>'
             '<p>En az 15 benzersiz hücre hattı olan DepMap doku grupları. '
             'Tabloda üç tekrarın ortalama MAE değerleri yer alır.</p>')
    body += table(('Doku', 'Hat', 'Doku', 'Ridge', 'Sinir ağı', 'Doku + ridge', 'Doku + sinir ağı'),
                  subgroup_rows)
    body += '</details><details><summary>GDSC2 kanser türüne göre RNA-seq kapsaması</summary>'
    body += table(('Kanser türü', 'GDSC2', 'RNA-seq eşleşti', 'RNA-seq eksik',
                   'Kimlik eksik/belirsiz', 'Kapsama'), coverage_rows)
    body += '</details><p><a href="#external">Paklitaksel CTRPv2 dış doğrulama sonuçları</a>.</p></section>'
    screen = Path('Onco_Research_Pilot.html')
    source = screen.read_text()
    marker = '<section id="validation">'
    if marker in source:
        source = source.split(marker, 1)[0] + '</html>'
    screen.write_text(source.replace('</html>', body + '\n</html>'))


if __name__ == '__main__':
    main()
