# Ham doz ve yanıt kapsamı

Dört çiftin bileşikleri `drug_map.csv` dosyasında sabittir.
`prepare_two_drug_auc.py --drug-map` ile aynı pencere için AUC hesaplanır.
Bu denetimde eğitim aday listesi, DepMap Model.csv dosyasında PatientID
dolu olan ModelID değerlerinden, `model_id` başlıklı tek kolon olarak
oluşturuldu. Hazırlama betiği bu listeyi RNA-seq dosyasındaki kimliklerle kesiştirir.

```sh
python3 prepare_two_drug_auc.py GDSC2_raw.csv CTRPv2 Model.csv expression.csv expression_candidates.csv fresh_labels --drug-map alternative_pair_raw_audit/drug_map.csv
python3 audit_alternative_raw_pairs.py fresh_labels alternative_pair_raw_audit/drug_map.csv Model.csv fresh_labels two_drug_external/training.csv two_drug_external/cohort.csv prism_two_drug_test/cohort.csv
python3 audit_alternative_dose_grids.py GDSC2_raw.csv alternative_pair_raw_audit/drug_map.csv measured_grids.csv
```

Plaka ızgarası denetimi kimlik, plaka kontrolü ve iki ilaç için donör
eşleşmesinden önceki ölçüm kapsamıdır. Alternatif pencereler yalnızca bu
ızgara tablosunda hesaplanır. Ana pencerenin AUC ve sınıf sayıları sabittir.
CTRPv2 sınıf sayıları eğitim olmadan yalnızca ölçüm kapsamını gösterir.
