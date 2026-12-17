# Paklitaksel ve SN-38 dış testinin yeniden üretimi

DepMap Public 24Q2, GDSC2 27 Ekim 2023 ham kuyu verileri ve CTRPv2 v20 kullanıldı.
Yerel girdileri `source_sha256.txt` ile karşılaştırın. DepMap RNA-seq kolonları
ve kaynak sürümü eğitim ile testte ortaktır. İlaç yanıtı etiketleri ayrı
taramalardan gelir. `shared_line_diagnostic.csv` tablosundaki hatlar test
performansından çıkarılmıştır.

```sh
python prepare_two_drug_auc.py /path/to/gdsc2_raw.csv /path/to/CTRPv2 /path/to/Model.csv /path/to/expression.csv paclitaxel_auc/split.csv fresh_labels
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python evaluate_two_drug_auc.py fresh_labels /path/to/expression.csv /path/to/Model.csv fresh_test
```

Python ortamı için `requirements-trees.txt` dosyasına bakın. Sabit model
dosyası joblib biçimindedir. Doğrulama amaçlı sonuçlar tahmin tablosunda bulunur.
