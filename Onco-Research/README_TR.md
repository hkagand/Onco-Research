# Onco Research · Paklitaksel duyarlılık pilotu

Pilotun sorusu, tedavi öncesi RNA-seq ekspresyonunun yeni hücre hatlarında
paklitaksel doz–yanıt eğrisi alanını (AUC) tahmin etmeye katkı sağlayıp sağlamadığıdır.
Ana analiz GDSC2 ilaç kimliği 1080 ve 0.00001–0.01 deney konsantrasyonu aralığıyla
sınırlıdır. LN_IC50 ikincil analizdir. Her iki hedef için aynı bölmeler kullanılır.

## Sonuçları açma

Onco_Research_Pilot.html dosyasını tarayıcıda açın. Hücre hattında ilaç duyarlılığı
bölümünde eğitim ve test özeti yer alır. Her hedefin sonuç klasöründe:

- metrics.csv ayrılmış test kümesinde MAE, RMSE ve Spearman değerlerini içerir.
- paired_bootstrap.csv sinir ağı ile ridge ve doku kökeni modellerini aynı test
  grupları üzerinde karşılaştırır. Negatif fark sinir ağı lehinedir. Aralıklar
  eğitilmiş modeller sabitken test gruplarının yeniden örneklenmesine dayanır.
- split.csv hücre hattı, bölme ve grubu gösterir.
- test_predictions.csv ölçülen ve tahmin edilen değerleri içerir.
- models.rds seçilen genler, eğitim standardizasyonu ve eğitilmiş regresyon
  modellerini içerir.

AUC hata değerleri ile LN_IC50 hata değerleri farklı ölçeklerdedir.
Bu bir hücre hattı değerlendirmesidir ve klinik doğrulama içermez.

## Eğitimi yeniden çalıştırma

Python 3 ve R gerekir. Veri dosyalarını kaynaklardan indirin:

1. [GDSC2 27 Ekim 2023 XLSX](https://cmp.cog.sanger.ac.uk/download/GDSC2_fitted_dose_response_27Oct23.xlsx)
2. [DepMap 24Q2 Model.csv](https://plus.figshare.com/ndownloader/files/46489732)
3. [DepMap 24Q2 RNA-seq](https://plus.figshare.com/ndownloader/files/46490878)

```sh
python3 prepare_paclitaxel.py GDSC2_fitted_dose_response_27Oct23.xlsx Model.csv OmicsExpressionProteinCodingGenesTPMLogp1.csv prepared
ONCO_RESPONSE=AUC Rscript train.R prepared/response.csv prepared/expression.csv prepared/model_mapping.csv 1080 auc_yeni
ONCO_RESPONSE=LN_IC50 Rscript train.R prepared/response.csv prepared/expression.csv prepared/model_mapping.csv 1080 ln_ic50_yeni
Rscript evaluate.R auc_yeni
Rscript evaluate.R ln_ic50_yeni
```

Eşleşme GDSC2 SANGER_MODEL_ID ve DepMap SangerModelID üzerinden kurulur.
Belirsiz eşleşmeler çıkarılır. Donör bilgisi varsa bölme donör bazındadır.
Gen seçimi ve standardizasyon eğitim kümesinde, ceza katsayısı seçimi doğrulama
kümesinde yapılır. İlk pilotun ve tekrarlı doğrulamanın sonuçları aynı ekrandadır.

Veri kaynağı: Broad DepMap, DepMap Public 24Q2, CC BY 4.0,
https://doi.org/10.25452/figshare.plus.25880521.v1

## Tekrarlı doğrulama

Hazırlanan aynı üç girdiyi kullanın:

```sh
Rscript validate_auc.R prepared/response.csv prepared/expression.csv prepared/model_mapping.csv validation_yeni
```

Ekrandaki doğrulama tablosu bu paketteki `validation/` klasöründen üretilir.
Yeni koşuyu ekrana geçirmek için paket klasöründen
`python3 render_validation.py validation_yeni` komutunu çalıştırın.

- Ana hedef paklitaksel AUC. Üç rastgele tohumla beş dış kat kullanıldı.
  Aynı donörün hatları birlikte tutuldu. Donör kimliği yoksa hücre hattı
  kimliği kullanıldı. Doku, katlara göre tabakalandırılmadı.
- Her dış eğitim kümesinde ayrı bir iç doğrulama parçasıyla ceza katsayısı
  seçildi, ardından model dış eğitim kümesinde yeniden uyduruldu.
  Gen seçimi ve ölçekleme ilgili eğitim bölümüne özeldir.
- Doku + RNA-seq modelleri, eğitimden öğrenilen doku ortalamasından sapmayı
  RNA-seq ile tahmin eder. Eğitimde görülmeyen dokulara genel eğitim ortalaması
  atanır.
- `coverage_by_cancer.csv` ve `match_audit.csv` eşleşme kaybını gösterir.
  `repeated_metrics.csv`, `lineage_metrics.csv`, `predictions.csv` ve
  `tuning.csv` tekrar, doku, hücre hattı ve model ayarı düzeyindeki sonuçları içerir.
  Her hücre hattı tekrar başına bir kez test edildi.
- Tekrar aralığı üç tekrarda gözlenen en küçük ve en büyük farktır.
  Tekrarlar aynı kohortu kullanır. Bu özet bir güven aralığı vermez.
  Bağımsız hücre hattı taramasındaki sonuçlar sonraki bölümde yer alır.

## CTRPv2 dış doğrulama

`frozen_ridge.rds` 472 GDSC2 hattıyla sabitlenen iki ridge modelini ve doku
ortalamalarını içerir. Önceki iç doğrulamadaki en sık seçilen ceza katsayıları
kullanıldı. Eşitliklerde daha yüksek ceza seçilir. Her iki model için katsayı 1.
CTRPv2 yanıtları model seçiminde veya parametre tahmininde kullanılmaz.

[CTRPv2 NCI arşivini](https://d1hp0ufb0xxisr.cloudfront.net/CTD2/Broad/CTRPv2.0_2015_ctd2_ExpandedDataset.zip)
indirin. Safari arşivi otomatik açtıysa ZIP yerine açılan klasör de kabul edilir.

```sh
python3 prepare_ctrp.py CTRPv2.0_2015_ctd2_ExpandedDataset.zip Model.csv OmicsExpressionProteinCodingGenesTPMLogp1.csv ctrp_prepared
Rscript evaluate_ctrp.R frozen_ridge.rds ctrp_prepared/ctrp_auc.csv ctrp_prepared/ctrp_expression.csv ctrp_external
```

CTRPv2 bileşik, deney, hücre hattı ve kalite kontrolünden geçmiş eğri tabloları
birleştirilir. CTRP hücre hattı kimliği önce CCLE adı ve doku bilgisiyle, bu
eşleşme yoksa benzersiz normalize hücre hattı adıyla DepMap'e bağlanır. Her
eşleşme kuralı denetim dosyasına yazılır. CTRP eğri alanı eğriye dahil edilen
doz noktası sayısına bölünür ve aynı hattın birden çok sonucu varsa medyanı
alınır. Farklı doz protokolleri nedeniyle ana ölçüt mutlak hata yerine
Spearman sıra korelasyonudur.

Ana test yeni hücre hattı ve yeni olduğu doğrulanan donörleri içerir.
Donör kimliği eksik hatlar ve eğitimle örtüşen hatlar ayrı raporlanır.
Ridge ile doku kökeni korelasyonları arasındaki fark, aynı örnekler üzerinde
donör bazında bootstrap ile değerlendirilir. RNA-seq girdileri aynı DepMap
sürümünden gelir. Bu deney, bağımsız ilaç taramasına aktarımı sınar.

Dış test sonuçları `external_test/` klasöründe ve Onco Research ekranındadır.
Ana testte 398 hücre hattı ve 395 donör yer aldı. Eğitim örtüşmesi olan 367
RNA-seq eşleşmesi ayrı raporlandı. `strict_mapping_sensitivity.csv` yalnız
CCLE adı ve doku eşleşmesiyle gelen ana test kayıtlarını kullanır.

## Ortak doz aralığında sayısal AUC testi

Ham paklitaksel eğrileri **0,002–0,010 µM** aralığında birleştirildi. Aralık
doz ölçümlerinin kapsamasına göre belirlendi. Uygun eğriler iki sınırı kapsıyor
ve aralık içinde en az iki doz ölçümü içeriyor. Log-doz ekseninde doğrusal
interpolasyon ve trapez integrasyonu kullanıldı. İntegral log-doz genişliğiyle
bölünerek ortalama göreli canlılık elde edildi. Aralık dışına ekstrapolasyon
yapılmadı. Tekrarların kısmi AUC medyanı hat düzeyinde kullanıldı.

GDSC2 canlılığı ayrı ayrı her plakada (ilaçlı kuyu − blank ortalaması) /
(DMSO ortalaması − blank ortalaması) ile hesaplandı. CTRPv2 için DMSO'ya göre
normalize log2 değerleri doğrusal ölçeğe dönüştürüldü. Sonuçlar ham değere
sadık kalmak için 0–1 aralığında kırpılmadı. Hücre hattı ve donör örtüşmesi
önceki dış doğrulama kurallarıyla dışlandı. Önceden seçilen 256 gen ve ridge
cezası kullanıldı. Model katsayıları yeni AUC hedefiyle yalnız GDSC2 üzerinde
yeniden hesaplandı. CTRPv2 üzerinde model ayarı veya kalibrasyon yapılmadı.

538 GDSC2 eğrisinden 472 eğitim hattı, 402 CTRPv2 eğrisinden 391 dış test hattı
elde edildi. Eşit aralık ve integrasyon, taramalar arası deney koşullarının
etkisini kaldırmaz. Sayısal test, belirlenen dar doz aralığı ve bu iki
deneysel protokol için geçerlidir.

[Ham GDSC2 arşivi](https://cmp.cog.sanger.ac.uk/download/GDSC2_public_raw_data_27Oct23.zip)
ve [GDSC ham veri açıklaması](https://cog.sanger.ac.uk/cancerrxgene/GDSC_release8.5/GDSC_Raw_Data_Description.pdf)
yeniden üretim için kaynaklardır. Ham girdiler pakete gömülmemiştir.

```sh
python3 common_auc.py GDSC2_public_raw_data_27Oct23.csv CTRPv2/v20.data.per_cpd_avg.txt Model.csv paclitaxel_auc/split.csv external_test/ctrp_match_audit.csv external_test/ctrp_predictions.csv common_auc_curves_yeni
python3 select_frozen_expression.py OmicsExpressionProteinCodingGenesTPMLogp1.csv selected_genes.txt selected_expression.csv
Rscript evaluate_common_auc.R common_auc_curves_yeni/gdsc_labels.csv common_auc_curves_yeni/ctrp_labels.csv frozen_ridge.rds selected_expression.csv Model.csv common_auc_test_yeni
```

## CTRPv2 sayısal AUC kalibrasyonu

Aynı 0,002–0,010 µM aralığında önceden GDSC2 ile örtüşmesi nedeniyle ana test
dışında tutulan 354 CTRPv2 hattı kalibrasyon grubu olarak kullanıldı. Ridge
GDSC2'de sabit kaldı. Ana deney, kalibrasyon grubundaki ortalama tahmin
hatasını sabit bir düzeltme olarak ekler. İkincil analiz, sabit ve eğimi
kalibrasyon grubunda doğrusal regresyonla öğrenir. Referanslardan biri,
kalibrasyon grubundaki CTRPv2 medyanını her hatta atayan modeldir.

Değerlendirmede daha önce sonuçları raporlanmış 391 CTRPv2 hattı yeniden
kullanıldı. Bu hatların ve 389 donörün hiçbiri kalibrasyon grubunda yer almadı.
Güven aralıkları, sabit tahminler üzerinde donör bazlı eşleştirilmiş bootstrap
ile hesaplandı. Kalibrasyon parametrelerinin örnekleme belirsizliği bu
aralıklara dahil değildir. Bu çalışma geriye dönük bir CTRPv2 aktarım
analizidir. Sonucun başka bir taramaya aktarımı henüz test edilmedi.

```sh
python3 prepare_calibration.py CTRPv2/v20.data.per_cpd_avg.txt calibration_yeni
python3 select_frozen_expression.py OmicsExpressionProteinCodingGenesTPMLogp1.csv selected_genes.txt selected_expression.csv
Rscript calibrate_auc.R calibration_yeni/bridge_labels.csv selected_expression.csv calibration_yeni/results
```

Paketle gelen analiz `calibration/results/` klasöründedir ve Onco Research
ekranına eklenmiştir. `parameters.csv` kalibrasyon katsayılarını,
`paired_bootstrap.csv` eşleştirilmiş karşılaştırmaları,
`predictions.csv` hat düzeyindeki değerlendirme tahminlerini içerir.

## Sabit kalibrasyonla üçüncü tarama uygunluğu

Ana analizdeki GDSC2 ridge modeli ve CTRPv2 sabit sapma düzeltmesi
`frozen_calibrated_auc.rds` dosyasında birleştirildi. Modelin mevcut CTRPv2
tahminleriyle aynı sonucu ürettiği doğrulandı.

[CCLE 2015 ham doz–yanıt CSV dosyası](https://data.broadinstitute.org/ccle_legacy_data/pharmacological_profiling/CCLE_NP24.2009_Drug_data_2015.02.24.csv)
üçüncü tarama adayı olarak incelendi. 503 paklitaksel kaydı vardı. 488 kayıt
benzersiz DepMap kimliğine bağlandı. Bunların 455'i önceki GDSC2 eğitim veya
CTRPv2 kayıtlarıyla hat veya bilinen donör düzeyinde örtüştü. Önceki veri
gruplarından farklı 33 hat/donör eşleşmesinin 27'sinde RNA-seq vardı.
CCLE paklitaksel ölçümlerinde en düşük doz 0,0025 µM olduğundan sabit
0,002–0,010 µM penceresinin tamamı hiçbir kayıtta ölçülmedi. Dış testte
sayısal performans puanı hesaplanmadı.

```sh
python3 audit_ccle.py CCLE_NP24.2009_Drug_data_2015.02.24.csv Model.csv OmicsExpressionProteinCodingGenesTPMLogp1.csv third_screen_yeni
Rscript lock_calibrated_model.R selected_expression.csv frozen_calibrated_auc_yeni.rds
```

`third_screen/audit.csv` kayıt bazında eşleşme, örtüşme, RNA-seq ve doz aralığını
gösterir. `third_screen/summary.csv` özet sayıları içerir. Genentech ham arşiv bağlantısına erişim sağlanamadı. gCSI'nin [Zenodo PharmacoSet](https://doi.org/10.5281/zenodo.4737437)
sürümü indirildi ve MD5 doğrulandı. 550 paklitaksel eğrisi, 496 örnek
etiketine karşılık geldi. RNA-seq bulunan 23 yeni hücre hattı tespit edildi.
Tüm eğriler pencereyi çevreledi, fakat her birinde pencere içinde yalnız bir
ölçülmüş doz vardı. En az iki gözlem koşuluyla test için uygun hat çıkmadı.

```sh
Rscript extract_gcsi.R gCSI2.rds gcsi_paclitaxel.csv
python3 audit_gcsi.py gcsi_paclitaxel.csv Model.csv OmicsExpressionProteinCodingGenesTPMLogp1.csv gcsi_yeni --dose-to-um 1 --viability-to-fraction .01
```

Uygunluk sonuçları `gcsi/summary.csv` ve `gcsi/audit.csv` dosyalarında.
Arşiv büyük olduğundan proje paketine dahil edilmedi.
