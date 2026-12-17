# Karboplatin etkileşimi için bağımsız çalışma verisi

## Açık kaynak denetimi

- **CALGB 40603 (NCT00861705).** [GSE154524](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE154524)
  açık işlenmiş RNA-seq sunuyor. İki Series Matrix dosyasında toplam
  389 benzersiz GEO örnek kaydı bulundu. Örnek alanlarında
  randomize karboplatin ve bevacizumab ataması veya pCR bulunmadı.
  [Veri yayını](https://www.nature.com/articles/s41523-025-00740-z)
  fenotip için dbGaP phs003801.v1.p1 ve RNA-seq için phs001863.v1.p1
  erişimlerini bildiriyor. Talepte eşleştirme anahtarı ayrıca doğrulanmalı.
- **GeparSixto (NCT01426880).** RNA-seq erişim kaydı
  [EGA EGAD00001010201](https://ega-archive.org/datasets/EGAD00001010201).
  Randomize atama, pCR ve RNA-seq bağlantı anahtarının hangi yetkili
  paketle sağlanacağı veri sorumlusuyla doğrulanmalı.

[Birleşik yayın](https://doi.org/10.1200/OA-26-00101) RNA-seq analizinde
CALGB için 351, GeparSixto için 262 hasta bildiriyor. BrighTNess hariç
toplam 613, erişimden önce bilinen iyimser bir planlama tavanıdır.
Önceki varyans ve 1:1 atama varsayımlarıyla 10 yüzde puanlık
etkileşimde yaklaşık %73 güç verir. Rejim uygunluğu, örnek kalite
kontrolü, eksik yanıt, merkez ve çalışma farkları henüz hesaba alınmadı.

## Veri erişim talebinde belirtilecek alanlar

- Çalışma içi takma hasta kodu ve RNA-seq örnek eşleştirme anahtarı.
- Biyopsinin tedavi öncesi olduğunu gösteren alan ve RNA-seq kalite bilgisi.
- Randomize karboplatin ataması, CALGB'de ayrıca bevacizumab ataması.
- Rejim bileşenleri, TNBC uygunluğu, pCR tanımı ve ypT0/is ypN0 durumu.
- Erişim izni ve ortam koşullarının hangi veri bileşenlerini kapsadığı.

CALGB'nin faktöriyel tasarımı ve GeparSixto'nun farklı kemoterapi zemini
nedeniyle önce her çalışma içindeki karboplatin–skor etkileşimi
ayrı hesaplanır. Ölçek ve pCR tanımı önceden uyumlaştırılır. Veri
görüldükten sonra gen seçimi veya eşik ayarı yapılmaz. Çalışmaların
uygunluğu teyit edilirse katsayılar ve belirsizlikleri birlikte
değerlendirilir. Erişim talebi gönderilmedi ve hasta düzeyinde dış
doğrulama yapılmadı.

## Erişim sağlandığında ilk yerel kontrol

İngilizce başvuru taslağı `TRIAL_DATA_REQUEST.md` dosyasındadır.
Onaylı ortamda sağlanan tabloları veri sözlüğüne göre
`external_trial_manifest_template.csv` başlıklarına eşleyin.
Bir satır bir takma hasta kodunu ve bir tedavi öncesi RNA-seq
örneğini temsil eder. Tedavi öncesi, RNA kalite doğrulaması ve TNBC
uygunluğu için doğrulanan değer `1` olur. Randomize atama ve pCR
için `1` ve `0` kodları kullanılır. Bilinmeyen değerler boş kalır.
GeparSixto'da bevacizumab ayrı bir randomize faktör olmadığından
bevacizumab atama alanını boş bırakın. CALGB'de iki atama da gerekir.

```sh
python3 clinical_validation/audit_external_trial_manifest.py linked_trial.csv --trial calgb40603
```

Araç anahtar eksikliği ve tekrarlarını, uygunluk, atama ve pCR
alanlarını denetler. Yalnızca toplu sayım çıkarır. Bu sayımlar, dosya
bağlantısının veya kod dönüşümünün tıbbi doğruluğunu ayrıca teyit
etme gereğini ortadan kaldırmaz. Boş şablon ve sentetik kayıtlarla
denendi. Yetkili hasta verisi bu depoya veya sohbet ortamına eklenmez.

## Yetkili veride çalışma bazında etkileşim hesabı

`evaluate_external_carboplatin.py` temiz manifest ve aynı RNA-seq
örnek kodlarını içeren geniş CSV alır. Ekspresyon CSV'si
`rnaseq_sample_code` ile BrighTNess karşılaştırmasında kullanılan
48 sabit gen sembolünü içerir. Değerler uyumlaştırılmış log2
ölçeğinde olmalıdır. Dönüşüm, birim ve gen eşleme kuralları
sonuçlar görülmeden veri sözlüğünden doğrulanır.

```sh
python3 clinical_validation/evaluate_external_carboplatin.py linked_trial.csv log2_expression.csv --trial calgb40603
```

Araç sabit gen ağırlıklarını yükler. Genleri ve birleşik skoru
çalışma içinde sonuçlardan bağımsız merkezler ve ölçekler. Katsayı,
bir çalışma içi standart sapmalık skor artışına karşılık mutlak
pCR farkındaki değişimdir. Doğrusal olasılık modeli ve HC3
standart hatası kullanılır. CALGB'de randomize bevacizumab
atamaları ayrı tabakalarda değerlendirilir. GeparSixto tek tabaka
olarak değerlendirilir. Çalışmalar arası birleştirme, tedavi sırası
ve hasta tahmini üretilmez.

Eksik, tekrar eden veya uyuşmayan anahtarlar değerlendirmeyi
engeller. Araç yalnızca toplu sayılar ve belirsizlik aralıkları
üretir. Sentetik veride çalışan akış ve reddedilen girdiler
denendi. Gerçek dış kohort sonucu henüz mevcut değildir.
