# 0,002–0,020 µM ortak pencere

Beş bileşiği önceki ham veri incelemesinden aynı kimliklerle aldık. AUC hedefi
bu çalışmada 0,002–0,020 µM aralığındaki normalize log-doz integralidir.
Uçlar ölçülmüş dozlarla çevrelenmeli ve pencere içinde en az iki ayrı
ölçülmüş doz bulunmalıdır. Eğitim aday kimlikleri, DepMap 24Q2 Model.csv
dosyasındaki bilinen PatientID ve tekil SangerModelID üzerinden seçildi.
RNA-seq kapsamı hazırlama aşamasında denetlendi.

```sh
python3 prepare_two_drug_auc.py GDSC2_raw.csv CTRPv2 Model.csv expression.csv alternative_wide_auc/training_candidates.csv fresh_wide_labels --drug-map alternative_pair_raw_audit/drug_map.csv --lower .002 --upper .02
python3 audit_alternative_raw_pairs.py fresh_wide_labels alternative_pair_raw_audit/drug_map.csv Model.csv fresh_wide_labels two_drug_external/training.csv two_drug_external/cohort.csv prism_two_drug_test/cohort.csv
```

Her çift için, GDSC2'de herhangi bir eşlenik geçerli etiketi olan donör
CTRPv2 test aday grubundan çıkarılır. Donör başına alfabetik olarak ilk
uygun ModelID alınır. Önceki iki ilaçlı kohortları da hariç tutan
duyarlılık sayımı ayrı raporlanır. Sınıf sayıları ölçülen AUC'lerin yönüne
dayanır ve bir model performans ölçütü değildir.
