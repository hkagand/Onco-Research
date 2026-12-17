from pathlib import Path

from render_validation import load, table


def fmt(value):
    return f'{float(value):.3f}' if value != 'NA' else '—'


path = Path('Onco_Research_Pilot.html')
screen = path.read_text().split('<section id="common-auc">', 1)[0].rstrip()
if screen.endswith('</html>'):
    screen = screen[:-len('</html>')].rstrip()
metrics = load(Path('common_auc_test'), 'metrics.csv')
labels = {'training_mean': 'GDSC2 genel ortalaması', 'lineage_only': 'Doku kökeni',
          'ridge': 'RNA-seq + ridge', 'lineage_ridge': 'Doku + RNA-seq + ridge'}
body = ('<section id="common-auc"><h2>Paklitaksel · ortak dozda sayısal AUC</h2>'
        '<p>0,002–0,010 µM · 472 GDSC2 eğitim hattı · 391 bağımsız CTRPv2 test hattı</p>')
body += table(('Model', 'MAE ↓', 'RMSE ↓', 'Ortalama sapma', 'Spearman ↑'),
              [(labels[r['model']], *(fmt(r[k]) for k in ('mae', 'rmse', 'bias', 'spearman')))
               for r in metrics])
body += ('<p>Pozitif sapma, tahminin ölçümden ortalama ne kadar yüksek olduğunu gösterir. '
         'Ridge sıralama sinyalini korudu. Sayısal tahminler CTRPv2’de yukarı kaydı ve '
         'ridge ortalama mutlak hatada GDSC2 genel ortalamasını geçemedi.</p></section>')
path.write_text(screen + '\n' + body + '\n</html>\n')
