# AZD7762–tanespimisin taramalar arası kalibrasyonu

Düzeltme, GDSC2 eğitimindeki ve CTRPv2'de eşlenik AUC kaydı olan 169 aynı
hücre hattından hesaplanır. İlaç başına CTRPv2 eksi GDSC2 farkının
donör medyanı alınır. Bu donörler 573 CTRPv2 test donöründen ayrıdır.
Aynı ofset basit referans, Ridge ve MLP tahminlerine uygulanır.
Doğrudan fark modeline iki ofsetin farkı uygulanır. Dış kohort önceden
incelenmiştir. Bootstrap aralıkları sabit ofset altında test donör
örneklemesini yansıtır.

```sh
OPENBLAS_NUM_THREADS=1 python calibrate_two_drug_transfer.py azd7762_tanespimycin fresh_calibration --labels alternative_wide_auc --drug-ids 1022 1026 --direct-predictions azd7762_direct_contrast/predictions.csv
OPENBLAS_NUM_THREADS=1 python audit_two_drug_discrimination.py fresh_calibration/predictions.csv azd7762_tanespimycin/cohort.csv fresh_discrimination --drug-ids 1022 1026
```
