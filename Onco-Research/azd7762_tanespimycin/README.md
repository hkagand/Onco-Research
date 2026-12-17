# AZD7762–tanespimisin keşifsel dış test

GDSC2'de 232 donör, CTRPv2'de 573 eğitim dışı donör kullanıldı.
0,002–0,020 µM AUC etiketleri `alternative_wide_auc` dizininden alınır.
Model ayarı yalnızca GDSC2 içinde donör gruplu beş katlı doğrulamada
MAE ile seçilir. RNA-seq genleri ve ölçekleme her eğitim katında yeniden
hesaplanır. Sabit ilaç ortalaması, eğitim grubunun iki ilaç için ayrı
ortalama AUC değeridir. CTRPv2 eşik veya kalibrasyon seçmek için kullanılmadı.
Alt grup yalnızca önceki paklitaksel–SN-38 çift deneylerinde olmayan donörleri
gösterir. Bu analiz keşifseldir.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python evaluate_two_drug_auc.py alternative_wide_auc expression.csv Model.csv fresh_model --paired-labels alternative_wide_auc/paired_labels.csv --pair-names AZD7762 Tanespimycin --drug-ids 1022 1026
OPENBLAS_NUM_THREADS=1 python audit_two_drug_discrimination.py fresh_model/predictions.csv fresh_model/cohort.csv fresh_full --drug-ids 1022 1026 --raw
OPENBLAS_NUM_THREADS=1 python audit_two_drug_discrimination.py fresh_model/predictions.csv fresh_model/cohort.csv fresh_novel --drug-ids 1022 1026 --raw --new-donors fresh_model/external_subgroups.csv
```
