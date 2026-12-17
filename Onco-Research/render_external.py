from pathlib import Path

from render_validation import load, table


def fmt(value):
    return f'{float(value):.3f}' if value != 'NA' else '—'


def main():
    results = Path('external_test')
    metrics = load(results, 'ctrp_metrics.csv')
    differences = load(results, 'ctrp_paired_bootstrap.csv')
    screen = Path('Onco_Research_Pilot.html')
    source = screen.read_text().split('<section id="external">', 1)[0].rstrip()
    if source.endswith('</html>'):
        source = source[:-len('</html>')].rstrip()
    scopes = {'new_donor_and_line': 'Yeni hat ve donör',
              'new_line_donor_unknown': 'Yeni hat, donör bilinmiyor',
              'training_overlap': 'GDSC2 eğitiminde örtüşme'}
    models = {'lineage_only': 'Doku kökeni', 'ridge': 'RNA-seq + ridge',
              'lineage_ridge': 'Doku + RNA-seq + ridge'}
    body = ('<section id="external"><h2>Paklitaksel · CTRPv2 dış doğrulama</h2>'
            '<p>GDSC2 modeli 472 hatla sabitlendi. CTRPv2 yanıtları eğitim ve model seçimi '
            'dışında tutuldu.</p>')
    body += table(('Test kapsamı', 'Hücre hattı', 'Model', 'Spearman'),
                  [(scopes[r['scope']], r['n'], models[r['model']], fmt(r['spearman']))
                   for r in metrics])
    body += '<h3>Yeni hat ve donörlerde doku kökeni modeline göre fark</h3>'
    body += table(('Model', 'Spearman farkı', '%95 bootstrap alt', '%95 bootstrap üst'),
                  [(models[r['model']], fmt(r['delta_spearman']), fmt(r['lower_95']),
                    fmt(r['upper_95'])) for r in differences])
    body += ('<p>Pozitif fark RNA-seq eklenen model lehinedir. Doz protokolleri farklı '
             'olduğu için değerlendirme duyarlılık sıralamasına dayanır.</p></section>')
    screen.write_text(source + '\n' + body + '\n</html>\n')


if __name__ == '__main__':
    main()
