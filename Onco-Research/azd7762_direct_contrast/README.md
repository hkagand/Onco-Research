# Doğrudan AUC farkı tahmini

Hedef, AZD7762 AUC eksi tanespimisin AUC. Pozitif skor tanespimisin
lehine. Önceki keşifsel deneyin 232 eğitim ve 573 dış test donörü,
gen seçimi yaklaşımı ve model ayar ızgarası kullanıldı. Ayar seçiminin
kaybı artık hedef farkın GDSC2 iç çapraz doğrulama MAE'sidir.
CTRPv2 kohortu daha önce incelendi. Model ve eşik seçimi dış etiketlerle
yapılmadı. Karşılaştırma aralıkları sabit tahminlerde 10.000 eşleştirilmiş
donör bootstrap örneğine dayanır.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python evaluate_direct_auc_difference.py alternative_wide_auc/paired_labels.csv azd7762_tanespimycin expression.csv fresh_direct
```
