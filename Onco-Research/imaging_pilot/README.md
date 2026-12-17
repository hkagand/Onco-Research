# MR ve tümör maskesi için araştırma pilotu

Bu pilot, mevcut NIfTI görüntüleyicinin ve maske ölçümlerinin doğruluğunu
değerlendirir. Bir klinik tedavi veya segmentasyon modelini değerlendirmez.

## Yazılım ön testi

`python3 imaging_pilot/make_test_files.py /tmp/onco-imaging-test`

Görüntü ve maske aynı 8 × 8 × 8 ızgaradadır. Maske 48 tümör vokseli içerir.
Voksel boyutu 2 × 3 × 4 mm, beklenen hacim 1,152 mL, görüntü eksenlerine
göre sınır boyutları 8 × 9 × 16 mm'dir. Ekran hacmi iki ondalığa yuvarlar.

| Senaryo | Beklenen davranış |
| --- | --- |
| image.nii + mask.nii veya mask.nii.gz | Uyum mesajı, bindirme ve 1,15 mL |
| shifted_mask.nii | Boyutlar eşit olsa da sonuçlar ayrı kesitlerde |
| singular_mask.nii | Konum doğrulanamaz ve fiziksel hacim gösterilmez |
| empty_mask.nii | Boş maske uyarısı, fiziksel hacim yok |
| invalid_mask.nii | Maske reddedilir, önceki geçerli dosya korunur |

## Gerçek veri pilotu

Merkezce onaylanan ortamda araştırma kimliğiyle kayıtlı, kimlik bilgileri
temizlenmiş bir MR ve uzman maskesi çifti kullanın. Bu sürüm tek dosyalı
3B NIfTI-1 kabul eder. Hastaneden bir DICOM serisi geliyorsa dönüşümü
merkezin doğruladığı araçla yapın ve dönüşüm sonrasında yön ile birimi kontrol edin.
Dosya veya hasta kimliğini bu yazılım deposuna koymayın.

Uzman, aynı görüntü ile aynı maskeyi referans görüntüleyicide açar.
Her vaka için görüntünün yönünü, maske hizasını ve kenarlarını en az
üç kesitte karşılaştırın. Aynı maskenin hacim ve eksenlere paralel
sınır kutusu değerlerini iki araçtan kaydedin. Arayüzün yuvarlanmış
değerini raporlarken toleransı iki aracın çıktı hassasiyetine göre
pilot başlamadan tanımlayın. Farklı yöntemle hesaplanan çapı sınır
kutusuyla karşılaştırmayın. Maskenin doğruluğunu ayrıca uzman değerlendirir.
Konum, birim veya maskede uyuşmazlık varsa vaka başarılı sayılmaz.

Boş `imaging_results_template.csv` dosyasına yalnızca araştırma kimliği ve
karşılaştırma sonuçları yazılır. Gerçek vaka pilotu henüz yürütülmemiştir.

macOS üzerinde uygulamanın kendi JavaScript ayrıştırma ve ölçüm kodunu
test etmek için depo kökünden şu komutu çalıştırın:

```sh
swift imaging_pilot/verify_geometry.swift /tmp/onco-imaging-test
```

## Açık veride ilk gerçek MR karşılaştırması

BraTS 2021 eğitim vakası `BraTS2021_01017` kullanıldı. Kaynak,
[Zenodo kaydı 19541844](https://zenodo.org/records/19541844) içindeki
`BraTS2021_Training_Data.zip` arşividir. Arşivin MD5 değeri
`f5867b59f13d2415fb9a1c5fb46ea228` olarak doğrulandı. Bu, klinik
kökenli ve çalışma için ön işlenmiş bir FLAIR görüntüsüdür.
Çok sınıflı yayın etiketinden pozitif tüm etiketler birleştirilerek ikili
maske elde edildi. Kaynak görüntüler depoya eklenmedi.

```sh
python3 -m pip install nibabel
python3 imaging_pilot/compare_public_mri.py BraTS2021_01017_flair.nii.gz BraTS2021_01017_seg.nii.gz result.json --binary-mask-out mask.nii.gz
```

NiBabel ve uygulamanın JavaScript ölçüm kodu aynı fiziksel dönüşümleri,
98.447 pozitif vokseli, 98,447 mL hacmi ve 54 × 92 × 68 mm eksenlere paralel
sınır kutusunu verdi. Kesit başına maske sayımları sonuç dosyasındadır.
Karşılaştırma kabul toleransı fiziksel ölçümlerde mutlak 0,000001,
voksel sayısında tam eşleşmedir. Test JavaScriptCore üzerinde
uygulama kodunu çalıştırır. Tarayıcı dosya seçicisi, uzman görsel incelemesi
ve hastane kaynaklı ham DICOM akışı ayrı değerlendirme gerektirir.

## Tarayıcı entegrasyon kontrolü

İkili maskeyi `BraTS2021_01017_positive_labels.nii.gz` adıyla çıktı alıp
FLAIR ile aynı klasöre koyun. Sentetik dosyaları ilk bölümdeki komutla oluşturun.
Ardından:

```sh
python3 imaging_pilot/prepare_browser_check.py brats_files synthetic_files fresh_check
python3 -m http.server 8769 --bind 127.0.0.1 --directory fresh_check
```

Yerel `http://127.0.0.1:8769/test.html` sayfasında test uygulamanın gerçek dosya
girdilerine tarayıcı içinden dosya nesneleri verir. Beklenen başarı satırı
98,45 mL, 54 × 92 × 68 mm ve sıfır tabanlı 68, 103, 135. kesitlerde sırasıyla
3, 2530 ve 17 maskeli piksel içerir. Kaydırılmış maske kontrolünde MR
kesitine bindirme yapılmaz. Kontrol, işletim sisteminin dosya seçme
penceresini ve uzman görsel değerlendirmesini kapsamaz.

### Pilotun ikinci ve üçüncü vakaları

İlk vakadan sonra arşiv sırasındaki 01018 ve 01019 aynı yöntemle
karşılaştırıldı. Hacimler sırasıyla 130,763 ve 161,243 mL idi.
Her iki vakada da fiziksel dönüşüm, hacim, sınır kutusu ve dört kesitteki
maske sayımı NiBabel ile eşleşti. Üç vaka daha sonra aynı tarayıcı
oturumunda uygulamanın dosya girdileri üzerinden sınandı. Her vakada üç
aksiyel kesitte maskeli piksellerin konumları NiBabel referansıyla birebir
eşleşti. Ekrandaki hacimler sırasıyla 98,45, 130,76 ve 161,24 mL idi.
Kaydırılmış kontrol maskesi görüntünün üzerine bindirilmedi.

Üç vakayı birden sınamak için kaynak klasöründe her vakaya ait orijinal
`_flair.nii.gz` ve `_seg.nii.gz` çiftlerini bulundurun. Çıktı için henüz
oluşturulmamış bir dizin adı verin. Bu kip kaynak dosyaların SHA-256
değerlerini denetler ve ikili maskeleri yeniden oluşturur.

```sh
python3 imaging_pilot/prepare_browser_check.py brats_files synthetic_files fresh_check --all-cases
python3 -m http.server 8769 --bind 127.0.0.1 --directory fresh_check
```

### Uzmanla görsel inceleme

[Kesit listesi](brats_visual_review.csv) her vaka için ekranın gösterdiği
bir tabanlı kesit numaralarını ve referans maske piksel sayılarını verir.
Görüntü ile üretilen `_positive_labels.nii.gz` maskesini hem Onco Research'te
hem referans görüntüleyicide açın. Referans görüntüleyici kesitleri sıfırdan
sayıyorsa listedeki numaradan bir çıkarın. Her kesitte anatomik yönü ve
bindirmenin konumunu karşılaştırın. Maske kenarını FLAIR görüntüsü üzerinde
inceleyip bulguyu kaydedin. Listedeki yön ve sınır değerlendirmeleri uzman
incelemesi tamamlanana kadar beklemede işaretlidir.

Dokuz karşılaştırmayı tek sayfada açmak için Pillow kurulu Python ortamında
üretim komutuna `--visual-review` ekleyin. Yerel sunucu üzerinden
`inceleme.html` sayfasını açın. Sayfa her kesitte gerçek uygulama
çıktısını NiBabel ile üretilen görselle yan yana gösterir. Uzman, yönü
referans görüntüleyicide kontrol ettikten sonra yön ve maske sınırı
değerlendirmelerini girip CSV olarak indirebilir. Boş değerlendirmeler
“İncelenmedi” olarak dışa aktarılır. Üretilen görüntüler depoya eklenmez.

## İlk DICOM pilotunda kaydedilecekler

Tek bir araştırma vakasıyla başlayın. Aynı MR serisine ait uzman maskesini
ve merkez tarafından doğrulanmış dönüşüm aracının adını ve sürümünü
hazır bulundurun. Görüntüleri merkezin araştırma ortamında tutun. İnceleme
tablosuna yalnızca araştırma kodunu ve karşılaştırma ölçümlerini yazın.

| Kontrol | Kaydedilecek kanıt |
| --- | --- |
| Kaynak seri ve dönüşüm | MR sekansı, dönüştürücü sürümü, çıktı boyutları ve mm cinsinden voksel aralığı |
| Anatomik yön | DICOM referans görüntüleyicisi ile dönüştürülmüş NIfTI arasında sağ–sol, ön–arka ve üst–alt yön kontrolü |
| Maske konumu | Aynı fiziksel uzay doğrulaması ve maske alt, orta ve üst bölgelerinden en az üç kesitte görsel karşılaştırma |
| Ölçüm | Aynı ikili maskeden iki araçta hacim ve görüntü eksenleri boyunca sınır kutusu. Çıktı hassasiyeti ve kabul toleransı incelemeden önce kaydedilir |
| Sonuç | Uyumlu, uyuşmazlık var veya inceleme bekliyor. Uyuşmazlık varsa aşama ve kesit numarası yazılır |

DICOM dönüşümünden sonra MR ve maske aynı fiziksel ızgaradaysa depo kökünden
`compare_public_mri.py` ile uygulama ve NiBabel ölçümleri karşılaştırılabilir.
Aracın geçici görüntü kopyaları oluşturduğunu göz önüne alarak komutu
merkezin araştırma ortamında çalıştırın. Maskenin sınıf anlamlarını
incelemeden önce doğrulayın. Bu komut pozitif tüm etiketleri tek maskede
birleştirir. DICOM yön karşılaştırması ve uzman incelemesi ayrıca kaydedilir.

`--offline-review` ayrıca `BraTS_Inceleme.html` dosyasını üretir. Açık
BraTS pilotunun görüntüleri ve uygulama kodu tek HTML dosyasında bulunur.
Dosyayı tarayıcıda yerel olarak açabilirsiniz. Bu seçenek yalnızca
sağlama toplamları doğrulanan üç pilot vakasını paketler.

### Sentetik DICOM provası

macOS üzerinde pydicom ve NiBabel kurulu Python ortamı ile çalıştırın.
İkinci argüman henüz oluşturulmamış bir çıktı dizini olmalıdır.

```sh
python3 imaging_pilot/rehearse_dicom.py "$(command -v dcm2niix)" /tmp/onco-dicom-rehearsal
```

Yedi tek kesitli sentetik MR DICOM dosyası ters dosya adı sırasıyla yazılır.
Dönüştürme sonrası 504 vokselin fiziksel koordinatları ve yoğunlukları
bilinen DICOM ızgarasıyla karşılaştırılır. Aynı NIfTI ızgarasındaki 24
voksellik test maskesini uygulama ve NiBabel 0,576 mL ve 6 × 12 × 8 mm
olarak ölçtü. Prova dcm2niix v1.0.20261029 ile tamamlandı. Hastane serileri,
sıkıştırılmış DICOM ve çok çerçeveli MR bu provanın kapsamında değildir.

### Tek vaka için otomatik teknik kayıt

Merkezin araştırma ortamında, girdi klasöründe yalnızca incelenecek MR
serisi bulunurken aşağıdaki komutu çalıştırın. Maskeyi önceden dönüştürülen
MR ile aynı fiziksel ızgarada hazırlanmış NIfTI olarak verin. Çıktı için
henüz var olmayan bir dosya adı seçin.

```sh
python3 imaging_pilot/run_dicom_pilot.py "$(command -v dcm2niix)" anonymized_mr/ expert_mask.nii.gz pilot_record.json --input-kind research
```

Komut seri sayısını denetler, tek bir NIfTI üretir, maske ızgarasını
doğrular ve iki ölçümün karşılaştırmasını JSON'a yazar. Girdi dosya adları
ve DICOM kimlikleri kayda eklenmez. Geçici görüntüler çıktı klasörünün
içinde oluşturulur ve çalışma bitince kaldırılır. Bu otomatik kayıt
uzman incelemesini beklemede bırakır. Anatomik yönün kaynak DICOM ile
görsel karşılaştırmasını ayrıca değerlendirme tablosunda tamamlayın.

### Açık MR DICOM serileriyle dış teknik karşılaştırma

[dcm_qa TotalReadoutTime](https://github.com/neurolabusc/dcm_qa/tree/8215e3e991c699b4b14f8114087d6f9c52dad428/In/TotalReadoutTime)
verisinin sabit sürümü `8215e3e991c699b4b14f8114087d6f9c52dad428` ile
dcm2niix v1.0.20261029 sınandı. Bu Siemens D13D örneklerinde 28 adet 3B
NIfTI üretildi. Her hacmin affine matrisi ve ölçeklenmiş piksel değerleri
deponun yayımladığı NIfTI referansıyla tam eşleşti (17.496.000 voksel).
Bu deney dönüşümü sınar. Bir tümör maskesi kullanımı veya uzman
değerlendirmesi içermez. Kaynak görüntüler bu depoya eklenmedi.

```sh
python3 imaging_pilot/verify_public_dicom.py "$(command -v dcm2niix)" /path/to/dcm_qa
```

### Açık klinik T2 MR ve radyolog segmentasyonu

[QIN-PROSTATE-Repeatability](https://doi.org/10.7937/k9/tcia.2018.mr1ckgnd),
TCIA, CC BY 4.0. Veri yayını Fedorov ve ark., DOI
[10.1038/sdata.2018.281](https://doi.org/10.1038/sdata.2018.281).
NBIA üzerinden indirilen eşleşen seriler:

- MR: `1.3.6.1.4.1.14519.5.2.1.3671.4754.212056086412825832650405216150`
- SEG: `1.2.276.0.7230010.3.1.3.1426846371.9904.1513205204.604`

Önce MR serisini dcm2niix ile dönüştürün. Sonra
`verify_dicom_seg_pair.py <mr-dicom-klasörü> <seg.dcm> <mr.nii> <maske.nii.gz> 3`
komutunu çalıştırın. Komut aynı seri ve fiziksel uzaya ait 28 kaynak
kesitini ve seçilen 28 SEG çerçevesini doğrular. Prostat organ etiketi (3),
ara değerleme olmadan MR ızgarasına taşınır. Bu yardımcı yalnızca kaynak
MR ile aynı düzlem ve piksel yerleşimindeki ikili SEG etiketlerini işler.

Üretilen maskeyi `run_dicom_pilot.py` ile doğrulayın. Kaydedilen sonuçta
NiBabel ve uygulama 258.149 maskeli voksel ve 67,537 mL hacimde eşleşti.
Sonuç `qin_t2_pilot.json` dosyasındadır. Yerel uzman incelemesi beklemededir.
Ölçülen hacim prostat organ etiketine aittir. Görüntüler depoya eklenmedi.

### BraTS alt etiketleri ve sol–sağ yön kontrolü

BraTS2021_01017 kaynak maskesindeki 1, 2 ve 4 değerlerinin her biri
ayrı bir ikili maske olarak sınandı. NIfTI affine matrisi ve mm birimi
korundu. Her ikili maske için `compare_public_mri.py` ile uygulamanın
voksel sayısı, hacim, sınır kutusu ve kesit sayımları NiBabel ile
karşılaştırıldı. Sonuçlar `brats01017_label_checks.json` kaydındadır.

Yön kontrolünde aynı şekil ve maske değerleri korunarak x ekseni
yansıması yalnızca NIfTI affine matrisine uygulandı. Uygulamanın
`match()` kontrolü bu maskeyi uyumsuz olarak sınıflandırdı.
Bu test BraTS NIfTI dosyalarını kullanır. Ham beyin MR DICOM dönüşümü
ve tümör sınırının uzman incelemesi henüz yürütülmedi.
