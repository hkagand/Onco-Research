from pathlib import Path

from render_validation import load, table

results = Path('calibration/results')
metrics = load(results, 'metrics.csv')
comparisons = load(results, 'paired_bootstrap.csv')
params = load(results, 'parameters.csv')[0]
labels = {'source_mean': 'GDSC2 genel ortalaması',
          'ctrp_bridge_median': 'CTRPv2 kalibrasyon medyanı',
          'ridge_raw': 'Kalibrasyonsuz ridge',
          'ridge_offset': 'Ridge + ortalama sapma düzeltmesi',
          'ridge_affine': 'Ridge + sabit ve eğim düzeltmesi'}


def fmt(value):
    return '—' if value == 'NA' else f'{float(value):.3f}'


path = Path('Onco_Research_Pilot.html')
screen = path.read_text().split('<section id="auc-calibration">', 1)[0].rstrip()
if screen.endswith('</html>'):
    screen = screen[:-len('</html>')].rstrip()
body = ('<section id="auc-calibration"><h2>Paklitaksel · CTRPv2 sayısal AUC kalibrasyonu</h2>'
        '<p>0,002–0,010 µM · kalibrasyon 354 hat · değerlendirme 391 farklı hat</p>'
        '<p>Düzeltme, GDSC2 ile örtüşen hatların CTRPv2 ölçümlerinden öğrenildi. '
        'Değerlendirme hatları ve donörleri kalibrasyon dışında kaldı.</p>')
body += table(('Model', 'MAE ↓', 'RMSE ↓', 'Ortalama sapma', 'Spearman ↑'),
              [(labels[row['model']], *(fmt(row[k]) for k in ('mae', 'rmse', 'bias', 'spearman')))
               for row in metrics])
body += ('<h3>Aynı test hatlarında MAE farkı</h3>'
         '<p>Negatif fark kalibre modelde daha düşük hata anlamına gelir.</p>')
body += table(('Model', 'Karşılaştırma', 'MAE farkı', '%95 bootstrap aralığı'),
              [(labels[row['model']], labels[row['reference']], fmt(row['delta_mae']),
                f"{fmt(row['lower_95'])} ile {fmt(row['upper_95'])}") for row in comparisons])
body += (f'<p>Ana düzeltme, ham ridge tahminine {fmt(params["offset"])} ekler. '
         'Sabit ve eğim düzeltmesi ikincil analizdir.</p>'
         '<p>Bu geriye dönük değerlendirmede daha önce kullanılmış CTRPv2 test grubu '
         'yeniden analiz edildi. Bağımsız bir üçüncü taramada doğrulama bekliyor.</p></section>')
path.write_text(screen + '\n' + body + '\n</html>\n')
