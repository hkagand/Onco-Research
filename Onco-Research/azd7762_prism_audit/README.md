# AZD7762–tanespimisin PRISM kapsamı

PRISM 19Q4 v4 HTS002 doz serisi, 0,002–0,020 µM pencere ve aynı DepMap 24Q2
kimlikleri kullanıldı. GDSC2 eğitim, mevcut CTRPv2 test ve önceki
paklitaksel–SN-38 kohortlarındaki donörler bağımsız test adayı sayılmadı.
`eligible_labels.csv` dosyası, aynı hat ölçüm tanısı için örtüşen donörlerin
etiketlerini de içerir. Bu dosyanın tamamı bağımsız dış test olarak
kullanılamaz. `cohort.csv` etiketlerin kapsamını belirtir.

```sh
python3 audit_prism_two_drug.py downloads Model.csv expression.csv azd7762_tanespimycin fresh_audit --azd7762 --exclude-donors two_drug_external/training.csv two_drug_external/cohort.csv prism_two_drug_test/cohort.csv
python3 diagnose_prism_offset_transfer.py fresh_audit alternative_wide_auc/GDSC2_labels.csv azd7762_calibration/parameters.csv diagnostic.csv
```
