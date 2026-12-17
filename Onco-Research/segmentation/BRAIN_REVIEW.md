# Tanı bilgisi olmadan beyin FLAIR incelemesi

Bu akış, kafatası çıkarılmış yaklaşık 1 mm izotropik beyin FLAIR serisinden deneysel bölge taslakları çıkarır. Meme DCE akışı aynı çekimin kontrast öncesi ve erken sonrası fazlarını kullanır. Görüntü incelemesi tümör tanısı veya tümör maskesi girişi olmadan başlatılabilir.

Bileşenler hacme göre listelenir ve en büyük altı aday gösterilir. Bu sıra malignite olasılığı olarak kullanılmaz. Bir aday inceleme için seçildiğinde dönülebilir 3B yüzey açılır. İlaç taşınımı için hekim bir maskeyi seçer.

- Hazırlanmış BraTS 01019 ile karşılaştırmada en büyük adayın Dice değeri 0,684 ve referans alan kapsamı yaklaşık %53'tür. Bu tek örnek, hasta düzeyinde tümör saptama performansını ölçmez.
- Aday işaretlenmemesi, uygun olmayan seri ve işlem hatası uygulamada ayrı durumlardır.
- Bağımsız tanısal değerlendirme için aynı protokolde, uzman değerlendirmesiyle tümörlü ve tümörsüz olarak etiketlenmiş olgular gerekir. Küçük lezyonları, tümör dışı değişiklikleri ve farklı cihazları içeren örneklemde vaka düzeyinde duyarlılık, özgüllük ve hasta başına yanlış işaret sayısı ölçülmelidir.

Ham FLAIR denemesinde NIMH sağlıklı gönüllü veri setindeki ON10965 serisi SynthStrip ile çalıştırıldı. Bu cihazdaki işlem yaklaşık 350 saniye sonra çıktı dosyası oluşmadan sonlandı. Bu sürüm, FLAIR için hazırlanmış görüntü kullanır. [NIMH veri kaynağı](https://doi.org/10.18112/openneuro.ds005752.v2.1.0) · [SynthStrip](https://doi.org/10.1016/j.neuroimage.2022.119474)

## Farklı kaynakta davranış kontrolü

UK Biobank'ın 1 mm grup ortalaması FLAIR şablonunda model 258 bağlı bileşen oluşturdu. En büyük bileşen 1.191.389 voksel içeriyordu ve pozitif sinyalin yaklaşık %27,8'ini kapsıyordu. Bu çıktı, mevcut ilaç taşınımı çözücüsünün 300.000 voksellik sınırını aştı. Böyle bir durumda otomatik vaka maskesi atanmaz ve durum radyoloji incelemesi gerektiren geniş çıktı olarak gösterilir. [UK Biobank grup ortalaması kaynağı](https://www.fmrib.ox.ac.uk/ukbiobank/index.html)

Bu kontrol tıbbi olarak doğrulanmış bir eşik sağlamaz. Grup ortalaması, tek hastanın tanısal referans görüntüsü veya bir özgüllük kohortu olarak kullanılmaz. Aynı sürümün BraTS 01019 kontrolünde en büyük aday 88.886 voksel olarak kaldı ve 3B gösterim ile taşınım hesabına uyumlu olduğu doğrulandı.
