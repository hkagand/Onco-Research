# Hasta düzeyinde doğrulama taslağı

## İlk klinik soru

Önerilen başlangıç, klinik ortakla birlikte seçilecek tek tümör tipi ve
tek tedavi basamağında, tedavi öncesi klinik bilgilere MR özellikleri ve
RNA-seq eklemenin **uygulanmış tedaviye ölçülen yanıtı** tahmin etmeye
katkısını ölçmektir. Tümör tipi, basamak, tek rejim veya rejim grubu,
yanıt tanımı ve ölçüm zamanı veri incelemesinden önce klinik ortakla
sabitlenir. Örneklem boyutu olay sıklığı ve hedef kesinlik bilindikten
sonra hesaplanır. Hücre hattı AUC'si hasta yanıt etiketi olarak kullanılmaz.

## Veri ve plan

- Araştırma kimliğiyle aynı hastanın tedavi öncesi MR, uzman maskesi,
  RNA-seq, temel klinik değişkenleri, uygulanan rejimi ve ölçülmüş yanıtı eşleştirilir.
- Tahmin anı ilk tedaviden önce tanımlanır. Bu andan sonraki veriler
  yalnızca sonuç, takip ve denetim alanlarına yazılır.
- MR sekansı, maske kaynağı, RNA-seq platformu ve normalizasyon yöntemi
  kaydedilir. Eksik sonuç, ulaşılamayan takip ve veri kalitesi sorunları ayrı tutulur.
- Önce klinik değişkenlerle basit bir model kurulur. Sonra aynı hastalar
  ve bölmelerde klinik+MR, klinik+RNA-seq ve klinik+MR+RNA-seq sınanır.
  Gen seçimi, özellik ölçekleme ve model ayarı eğitim bölümlerinde yapılır.
- Hasta başına tüm kayıtlar aynı bölmede kalır. Geliştirme sonrasında
  model ve değerlendirme ölçütleri dondurulur. Farklı merkez veya dönemden,
  hedef hasta grubunu temsil eden bağımsız test tercih edilir.
- Yanıt türüne uygun ayırt etme ve kalibrasyon, güven aralıkları,
  eksik veride çalışabilirlik ve yeterli sayıda örneği olan alt gruplar
  raporlanır. Karşılaştırmalar aynı hastalarda yapılır.

Dış doğrulama tasarımı için [Riley ve ark., BMJ 2024](https://doi.org/10.1136/bmj-2023-074820).

## Üç tedavi sıralaması ayrı çalışma sorusudur

Bir hastanın gözlenen yanıtı, o hastanın almadığı rejimlerin sonucunu
göstermez. Önce aynı klinik kararda gerçekten seçenek olan üç rejim,
uygunluk koşulları, zaman sıfırı, izlem süresi, fayda ve toksisite
sonuçları belirlenir. Uygun randomize karşılaştırma bulunuyorsa başlangıç
kanıtı olarak değerlendirilir.

Gözlemsel veri kullanılacaksa her rejim için karşılaştırılabilir hasta
grupları ve ortak destek kontrol edilir. Tedavi seçiminde rol oynayan
değişkenler önceden tanımlanır. Her rejimin başlama anı ve takip tanımı
uyumlu kurulur. Eksik değişken, ölçülmemiş karıştırıcı ve seyrek rejim
belirsizliği ayrıca raporlanır. Tedaviler arasında yeterli örtüşme yoksa
hasta bazında sıralama raporlanmaz. Prospektif iş akışı değerlendirmesi,
ilaç sırasının hekim kararını ve hasta sonuçlarını nasıl etkilediğini
değerlendirir. Klinik ortak değerlendirmesi ayrı bir aşamadır.

Gözlemsel karşılaştırma için [TARGET bildirimi, BMJ 2025](https://doi.org/10.1136/bmj-2025-087179).

## Bugünkü durum

Kohort ve ölçülmüş hasta yanıtları sağlanmadı. Bu belge çalışma taslağıdır.
Klinik model eğitimi, hasta düzeyinde doğrulama ve üç tedavi karşılaştırması
henüz yapılmadı. `cohort_template.csv` hastane ortamında kullanılacak boş
veri şablonudur. Dosya referansları kurum içi tutulur. Tabloya doğrudan
kimlik bilgisi eklenmez. Tedavi başlangıcına göre zaman kodları kullanılır.

## Kohort dosyasının ön denetimi

Klinik ortak kapsamı ve değerlendirme penceresini sabitledikten sonra
kurum içi ortamda `audit_cohort.py` ile şablonu denetleyin. Tümör tipi,
tedavi basamağı, uygulanmış rejim, yanıt tanımı, iki yanıt etiketi ve
değerlendirme günü aralığı komutta açıkça verilir. Argümanlar için
`python3 clinical_validation/audit_cohort.py --help` kullanın.

Bu başlangıç denetimi hasta başına tek satırlı ve ikili yanıtlı bir
kohort içindir. MR ve RNA-seq zamanı tam gün olarak negatif olmalıdır.
Gün 0'da alındığı bildirilen örnekler bu çözünürlükte tedavi öncesi
olarak doğrulanamaz. Maske için `accepted`, takip için `complete`
kullanılır. Çıktı toplu sayımlardır. Hasta kimliği veya kurum içi dosya
yolu çıktıya yazılmaz. Bir satır birden fazla sorunda sayılabilir.
Her iki sonuç sınıfının bulunması, örneklem büyüklüğünün yeterli
olduğunu veya modelin doğrulandığını göstermez.

## Açık klinik RNA-seq kohortu ön incelemesi

[GEO GSE163882](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE163882)
tedavi öncesi meme kanseri biyopsileri ve neoadjuvan kemoterapi sonrası
patolojik yanıt etiketleri sunar. Series Matrix ve ek ekspresyon tablosu
`audit_gse163882.py` ile örnek kodları üzerinden birebir eşleştirildi.
`gse163882_audit.json` dosyasında toplu sayımlar ve kaynak dosya
sağlama toplamları bulunur. 222 örneğin 80'inde pCR ve 142'sinde rezidüel
hastalık (RD) kaydı vardır. Üç reseptörü negatif 90 örnekte sayılar
sırasıyla 38 ve 52'dir.

Bu, RNA-seq ve gözlenen tedavi yanıtı için bir fizibilite kohortudur.
İndirilen yapılandırılmış örnek alanlarında MR bağlantısı, merkez kodu
ve hasta başına rejim bilgisi bulunmadı. Bu kayıttan tek rejimli,
MR içeren protokol kohortu veya ilaç sıralaması çıkarılamaz.
Model eğitimi ve bağımsız dış test bu incelemede yapılmadı.

### GSE163882 hasta yanıtı modeli

`benchmark_gse163882.py <series-matrix.gz> <expression.csv.gz>` üç
karşılaştırma üretir. İlk referans eğitimdeki pCR oranıdır. İkinci model
yaş, ER, PR, HER2, derece ve evreyi kullanır. Üçüncü model bu değişkenlere
RNA-seq ekler. Her iki model L2 düzenlemeli lojistik regresyondur.
Dış beş kat aynı örnekleri iki model için de ayırır. İç üç kat, C
parametresini seçer. Eksik yaş medyanla doldurulur ve diğer klinik
değişkenlerin eksik kategorisi korunur. RNA-seq için log2(1+x) dönüşümü
uygulanır. Sabit özelliklerin çıkarılması, en yüksek ANOVA puanlı 50
özelliğin seçimi ve ölçekleme her eğitim bölümünde yeniden yapılır.

Bu analiz açık serideki 222 eşleşmiş örnek üzerinde keşif amaçlı iç
doğrulamadır. Merkez bazlı ayırma yapılamadı. MR katkısı, tek ilaç etkisi
ve bağımsız hasta kohortuna aktarım ölçülmedi. AUROC, ortalama kesinlik
ve Brier skoru her örneğin dış katta aldığı tahminlerle hesaplanır.
Sonuç kaydı `gse163882_benchmark.json` dosyasındadır.

### GSE123845 bağımsız kohortunda aktarım

[GEO GSE123845](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE123845)
içinden yalnızca T1 (tedavi öncesi) örnekleri seçildi. Her hastadan en
fazla bir örnek kullanıldı. GEO'nun pCR kodu 0, rezidüel hastalık kodu
1 olarak eşlendi. Bu yön, cerrahi patoloji alanlarında 0 kodlu
kayıtların invaziv rezidü ve nodal bulgu örüntüsüyle kontrol edildi.
Belirsiz veya eksik reseptör kodları çıkarıldı. Yaş ve tanı anındaki
ER, PR, HER2 iki kohortta ortak klinik girdiler olarak kullanıldı.
Evre ve derece bu karşılaştırmada kullanılmadı.

`test_gse123845_transfer.py`, GSE163882 ve GSE123845 için sırasıyla
Series Matrix ve ek ekspresyon dosyalarını alır. Tekil ortak gen
sembolleri ile eşleştirme yapılır. Gen seçimi, ölçekleme ve düzenleme
parametresi yalnızca GSE163882 ile belirlenir. GSE123845 etiketleri
performans hesabında kullanılır. Test sonuçlarına göre yeniden ayar,
kalibrasyon veya karar eşiği seçimi yapılmaz. AUROC farkı için dış
hastalarda, sonuç sınıfına göre katmanlı ve eşleştirilmiş 2.000 bootstrap
örneklemesi kullanılır. Bu aralık sabit eğitilmiş modelleri koşul alır.
Sonuç ve dosya sağlamaları `gse123845_transfer.json` kaydındadır.

### Sabit model ve kalibrasyon denetimi

`--freeze-output` seçeneği, GSE163882'de öğrenilen iki modelin
katsayılarını, klinik kodlamasını, RNA-seq özelliklerini ve ölçeklerini
JSON olarak kaydeder. GSE123845 tahminleri bu kayıttan yeniden
hesaplanarak sayısal olarak doğrulandı. GSE123845 üzerinde kalibrasyon
eğimi ve kesişimi yalnızca performansı tarif etmek için hesaplandı.
Tahminlere düzeltme uygulanmadı.

Üçüncü dış test için GSE270967, GSE240671, GSE260693 ve GSE231629'un
açık GEO örnek tabloları tarandı. Bu tablolarda sabit modelin dört
klinik girdisinin tamamı birlikte bulunmadı. Alan adları ve dosya
sağlamaları `third_cohort_metadata_audit.json` kaydındadır.
Bu nedenle bu dört adayda sabit modelin dış testi yapılmadı.

### BrighTNess RNA-seq alt kohortunda kol bazında yanıt

[GSE164458](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE164458)
randomize BrighTNess çalışmasının tedavi öncesi RNA-seq alt kohortudur.
A kolu veliparib ve karboplatin eklenen çalışma kolu, B kolu yalnızca
karboplatin eklenen çalışma kolu, C kolu çalışma kontrolüdür. Tüm kolların
ortak kemoterapi temeli için birincil yayına bakın
([Loibl ve ark.](https://doi.org/10.1016/S1470-2045(18)30111-6)).

`audit_brightness_arms.py` Series Matrix dosyasındaki planlanan kol
ve gözlenen patolojik tam yanıt (pCR) etiketlerini bir araya getirir.
482 örneğin tamamı, üç kol ve iki yanıt sınıfı içinde eşleşti.
Wilson oran aralıkları ve düzeltilmemiş Newcombe fark aralıkları
`gse164458_arms.json` dosyasındadır. Bu, RNA-seq alt kohortunun
betimsel analizidir. Tam randomize çalışma popülasyonunun sonuçları
ve hasta düzeyinde ilaç seçimi için çıkarım burada yapılmaz.

GSE164458'in açık Series Matrix tablosunda yaş bulunmadığından
dört girdili sabit model uygulanmadı. GSE192341'in örnek tablosunda
da yaş ve üç reseptör ayrı ayrı bulunmadı. Bu veri kaynakları
üçüncü sabit model testi için uygun olarak işaretlenmedi.

### BrighTNess MKI67 ve tedavi kolu etkileşimi

Önceki GSE163882 modelinin seçtiği genler arasından MKI67 tek keşif
adayı olarak belirlendi. GSE164458'in yayımlanmış log2 ekspresyon
tablosu 482 örnekte klinik tabloyla birebir eşleştirildi.
Karboplatin eklenen B kolu ile C kontrol kolunda 245 örnek
ve 109 pCR değerlendirildi. Veliparib içeren A kolu bu
karşılaştırmanın dışında tutuldu. Ekspresyon, karşılaştırmadaki
örnekler üzerinde ortalandı ve standart sapmaya bölündü.

İki lojistik model, kol ve ekspresyon ana etkileri ile kol ve
ekspresyon etkileşiminin eklenmesi açısından karşılaştırıldı.
Bir standart sapma MKI67 artışına karşılık etkileşim odds oranı
1,15 (%95 GA 0,66–2,01), olabilirlik oranı testi p=0,622 idi.
Bu keşif analizi, MKI67'nin karboplatin eklentisine göre yanıt
farkını değiştirdiğine dair net kanıt vermedi. Belirsizlik
nedeniyle eşik, hasta alt grubu veya tedavi sırası türetilmedi.
Kod `audit_brightness_mki67.py`, sonuç ve kaynak sağlamaları
`gse164458_mki67.json` dosyasındadır.

### BrighTNess çok genli imza karşılaştırması

GSE163882 modelinde sabitlenen 50 RNA-seq katsayısından 48'i
BrighTNess tablosunda eşleşti. GSG2 ve MGC12916 için değer
üretilmedi. Önceki gen katsayıları korunarak BrighTNess'in
yayınlanmış log2 verisinde her eğitim katına özgü merkezleme ve
ölçekleme yapıldı. Bu nedenle elde edilen skor platforma uyarlanmış
bir araştırma imzasıdır. Önceki modelin olasılık çıktısı değildir.

B ve C kollarında (245 örnek), sabit kol farkı ile RNA-seq skoruna
göre değişen kol farkı aynı beş test katında karşılaştırıldı.
Planlanan 1:1 B:C atama oranı altında hedef
`2*(2*treatment-1)*(pCR-0.5)` olarak hesaplandı. Bu hedefin
beklentisi randomizasyon varsayımları altında yanıt oranı farkıdır.
MSE, gürültülü dönüştürülmüş hedefe göre hesaplanır. Tek hastanın
tedavi etkisi doğrudan ölçülmez. RNA-seq alt kohortuna seçilimin
etkisi bu analizde ayrı olarak düzeltilmedi.

`benchmark_brightness_signature.py` sonuçları
`gse164458_signature.json` dosyasındadır. Dış katta sabit fark
MSE'si 0,9422, imzalı fark MSE'si 0,9508 idi. İmzalı model hiçbir
katta daha düşük hata vermedi. Bu keşif analizi, imzanın
karboplatin eklentisine göre hasta düzeyinde seçimde kullanılmasını
desteklemez.

### Etkileşim için örneklem büyüklüğü duyarlılığı

`plan_brightness_interaction.py`, sabit bir sürekli skorun bir standart
sapmalık artışında B–C patolojik tam yanıt farkındaki değişimi hedefler.
Kolların gözlenen tam yanıt oranları yalnızca Bernoulli varyanslarını
tahmin etmek için kullanıldı. Önceki etkileşim tahmini, gerçek etki
varsayımı olarak kullanılmadı.

Yaklaşım, kol başına birim skor varyansı ve çalışma planı için 1:1
atama altında iki taraflı 0,05 düzeyinde yaklaşık normal güç hesabıdır.
Skor ile ilişkili olasılık değişimlerinin Bernoulli varyanslarına
etkisi sabit varyans yaklaşımına alınmadı. Örneklem tabloları,
tek önceden belirlenmiş skor ve tek karşılaştırma içindir.
Yeni çalışmada değerlendirilebilir oranı %90 varsayılırsa ayrıca
kayıt hedefi verilir. %80 güçle 10 yüzde puanlık etkileşim için
732 değerlendirilebilir hasta, %90 güçle 978 hasta gerekir.
Bu hesap araştırma planlama senaryosudur. Klinik olarak anlamlı
etki büyüklüğü çalışma ekibi tarafından belirlenir.

Yöntemsel bağlam: [Riley ve ark.](https://pmc.ncbi.nlm.nih.gov/articles/PMC7401032/).
Sayısal senaryolar `brightness_interaction_power.json` kaydındadır.

### Genel yanıt eğilimini ayıran duyarlılık analizi

Aynı 245 BrighTNess hastası ve aynı beş dış kat üzerinde, genel pCR
olasılığı RNA-seq skoruyla tedavi kolu kullanılmadan tahmin edildi.
Eğitim hedeflerinden bu olasılık iç katlarda çapraz tahminle çıkarıldı.
Atama olasılığı B ve C arasında 1:1 olarak sabit tutuldu. İmza katsayısı
için ceza eğitim örneği sayısına eşitlendi. Bu ceza birim varyanslı
skorun eğimini cezasız eğimin yarısına indirir.

İki yaklaşım aynı dış hastalarda ve aynı genel yanıt modeliyle R-kaybı
üzerinden karşılaştırıldı. Sabit fark 0,23142, cezalı imza 0,23279
verdi. Düşük değer daha iyidir. Bu hata, önceki dönüştürülmüş hedefin
MSE'siyle doğrudan karşılaştırılmaz. Analiz aynı kohortta yöntemsel
duyarlılık kontrolüdür. Bağımsız doğrulama ve seçim eşiği üretmedi.
Kod ve kaynak sağlamaları `benchmark_brightness_residualized.py` ve
`gse164458_residualized.json` dosyalarındadır.
