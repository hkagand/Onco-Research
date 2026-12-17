# Onco Research 1.0 · Araştırma sürümü

Bu sürüm, kanser hücre hatlarında RNA-seq ve ilaç yanıtını inceleyen
yeniden üretilebilir bir araştırma prototipidir. Hasta bazında ilaç
seçimi ve doz önerisi için klinik doğrulama gereklidir.

## Açılış ve demo

[Adım adım kullanıcı kılavuzu](KULLANIM_KILAVUZU.html).

1. Proje ZIP'ini açın ve klasör yapısını koruyun.
2. `Onco_Research_Pilot.html` dosyasını açın. Yerel sunucu ile açmak için
   proje klasöründe `python3 -m http.server 8768 --bind 127.0.0.1`
   çalıştırıp [yerel araştırma ekranına](http://127.0.0.1:8768/Onco_Research_Pilot.html) gidin.
3. **Vaka akışı → Sentetik vakayı yükle → Aday kartlarını göster**
   adımları, geometri ve kurgusal imza kurallarıyla en fazla üç örnek kart üretir.
4. **Dış doğrulama** ve **Çok ilaçlı deney** bölümleri gerçek hücre hattı
   sonuçlarını, kaynak tablolara bağlantılarıyla gösterir.

## Sonuçların kapsamı

| Bileşen | Sonuç |
| --- | --- |
| Tek ilaç duyarlılığı | Paklitaksel Ridge, 398 CTRPv2 hattında Spearman 0,499 ile doku referansının 0,375 değerini geçti. |
| Sayısal AUC | Ortak doz penceresinde taramalar arası sapma görüldü. CTRPv2 köprü kalibrasyonu, ayrı CTRPv2 grubunda paklitaksel MAE'sini 0,292'den 0,196'ya düşürdü. |
| Birden çok ilaç | GDSC2 dört ilaçlı deneyde ve iki ilaçlı dış karşılaştırmalarda örneğe özgü sıralama için basit referansa karşı tutarlı kazanım gösterilemedi. |
| Yapısal docking | Deneysel poza yakın bazı adaylar bulundu. Tekrarlar arasında poz geri kazanımı düşük kaldı. |
| MR ve taşınım | Kullanıcı tarafından verilen uygun NIfTI maske ile geometri ölçülebilir. Taşınım çıktısı girilen parametrelere koşullu bir araştırma simülasyonudur. |
| Bütünleşik vaka | Üç adaylı ekran sentetik kuralları gösterir. Otomatik MR segmentasyonu, hasta RNA-seq tahmini, ortak multimodal eğitim ve klinik ilaç sıralaması için ayrı doğrulama gerekir. |

## Yeniden üretim

`python3 verify_release.py` saklanan sonuçları ve arayüz bağlarını kontrol eder.
`README_TR.md` veri kaynakları ve başlangıç deneylerinin adımlarını,
`reproduce.sh` ana istatistiksel iş akışını içerir. Daha sonraki deneylerin
çalıştırma komutları sonuç dizinlerindeki README dosyalarındadır. Proje ZIP'i
kod, işlenmiş sonuçlar ve sabit model dosyalarını içerir. Büyük ham kamu
verileri için kaynak bağlantıları ve mevcut SHA-256 kayıtları kullanılır.

Overleaf ZIP'ini **New Project → Upload Project** üzerinden yükleyin.
Ana belge `main.tex`, derleyici pdfLaTeX, kaynakça BibTeX.

## Klinik aşamanın tamamlanma koşulları

Tanımlı bir tümör ve tedavi bağlamında aynı hastaya ait görüntü, moleküler
profil, tedavi ve klinik yanıt verisi gerekir. Model ve değerlendirme
protokolü sabitlendikten sonra bağımsız klinik doğrulama, belirsizlik
değerlendirmesi ve hekim iş akışında prospektif test gerekir. Mevcut hücre
hattı taramaları bu klinik sonuçları ölçmez.

## Sade çalışma ekranı

Ana ekranda görüntü, tümör maskesi, hacim ve boyutlar görünür.
**Örnek görüntüyü aç** düğmesi sentetik MR ve maskeyi geri yükler.
**Yayılım simülasyonu** iki varsayımsal senaryonun sonucunu kısa bir cümleyle
açıklar. Sayısal tablo, kesit haritası ve denklemler açılır bölümlerdedir.
**Araştırma sonuçları** önce temel bulguları, ardından isteyenler için
doğrulama tablolarını ve yapısal deneyleri sunar.

## Gerçek veri pilotuna hazırlık

- [MR ve maske pilotu](imaging_pilot/README.md) ve [referans ölçüm şablonu](imaging_pilot/imaging_results_template.csv).
- [Hasta yanıtı ve üç tedavi karşılaştırması protokolü](clinical_validation/PROTOKOL.md) ve [boş kohort şablonu](clinical_validation/cohort_template.csv).

Sentetik NIfTI denetiminde beklenen hacim 1,152 mL ve ölçülen kutu boyutları
8 × 9 × 16 mm'dir. Gerçek hasta vakasında doğrulama için kimliksizleştirilmiş
MR, uzman maskesi ve referans görüntüleyici ölçümleri gerekir.
