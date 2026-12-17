# Vaka sonucu ve zamana bağlı araştırma simülasyonu

## Ekranı kullanma

1. **Vaka bilgileri** ekranında aynı vakaya ait MR ve varsa RNA dosyasını açın. Dosyalar bu vakaya aitse eşleşmeyi onaylayın.
2. **MR ve 3B** ekranında uyumlu bir maske yükleyin veya desteklenen MR protokolünde oluşturulan taslağı inceleyip kabul edin. Ölçülen hacim işaretli bölgeye aittir.
3. **Hekim özeti** ekranında karşılaştıracağınız en fazla üç bileşiği seçin ve **İlaçları karşılaştır** düğmesine basın. İlk deneme için **Taşınım ayarları → Sentetik bölgeyle dene** yolunu kullanabilirsiniz. Paklitaksel seçiliyse sentetik örnek hem serbest yayılım hem de hedef doluluğu gösterir.
4. **Vaka sonucu** ekranında simülasyon saatini değiştirin. **Kesit ve 3B haritayı aç** düğmesi, saat kaydırıcısıyla eşzamanlı çalışan MR haritasını açar. Haritayı **Serbest ilaç** veya varsa **Hedef doluluğu** katmanında inceleyin.
5. Eşleşen deneysel kompleks varsa **Bağlanma cebini 3B aç** bağlantısı aynı bileşiğin referans yapısını seçer. Protein ekranından doğrulanmış amino asit dizisiyle eşleşen, başka bir araçta üretilmiş PDB tahminini de yerelde açabilirsiniz.
6. **Karar ve öneri** bölümünde vakadaki kayıtları ve klinik bağlamla eşleşen çalışma seçeneklerini inceleyin. Uygulama bu araştırma simülasyonlarından kişisel tedavi sırası, doz veya tedavi süresi çıkarmaz.

## Grafiklerde görülen üç süre

| Ekrandaki değer | Nasıl okunur? |
| --- | --- |
| İç bölgeye ulaşma | İç bölgedeki ortalama serbest konsantrasyonun seçili görselleştirme eşiğine ilk ulaşma zamanı. |
| Doku içindeki kalıcılık | Aynı ortalamanın seçili eşik üstünde kaldığı toplam simülasyon süresi. Son kare eşik üstündeyse simülasyon sonrasındaki süre bilinmiyor. |
| Hedef ayrılma yarı ömrü | Serbest ilaç çekildiğinde, bu modelde başlangıçta bağlı hedeflerin yarısının boşalması için geçen süre. Pozitif, geri dönüşümlü bir ayrılma katsayısı gerekir. |

Zamanlar saklanan kareler arasında doğrusal kestirimle hesaplanır. İnce veya küçük bir maskede iç bölge tanımına uyan voksel bulunmayabilir. Yüzdeler serbest ilaç katmanında seçilen dış başlangıç konsantrasyonuna, hedef doluluğu katmanında erişilebilir hedef miktarına göredir. Eşik, görselleştirme için kullanılır ve terapötik eşik olarak değerlendirilmez.

## Model ve girdiler

Görüntüden gelen fiziksel voksel boyutları ve maske, difüzyon, Darcy akışı, doku kaybı ve etkin sınır geçirgenliğini kullanan sonlu hacim hesabının geometrisini verir. Dış serbest ilaç düzeyi pozitif bir başlangıç değeriyle başlar ve seçilen üstel azalma katsayısını izler. Bu, damar ve plazmadan ölçülmüş hasta eğrisi yerine bir araştırma sınır koşuludur.

Geri dönüşümlü kinetik sağlandığında model, her vokselde serbest ilacı etkin erişilebilir hedef havuzuna bağlar. (F) serbest ilaç, (B) hedefe bağlı ilaç, (B_{max}) erişilebilir hedef konsantrasyonudur.

```text
dB/dt = k_on × F × (B_max − B) − k_off × B
Hedef doluluğu = B / B_max
Ayrılma yarı ömrü = ln(2) / k_off
```

Yerel bağlanma adımı (F+B) toplamını korur. Ağda yalnız serbest ilaç taşınır ve doku kaybı serbest ilaca uygulanır. RNA ifadesi ve PDB koordinatları ilacın bu katsayılarına çevrilmez. Gerçek deney girdileri için aynı bileşik, hedef, doku ve ölçüm koşuluna ait kaynak bilgisi gerekir. Kimyasal katalog kullanıldığında, molekül ağırlığına bağlı difüzyon düzeltmesi ve ortak geçirgenlik aralığı varsayımsaldır. Kesit ve 3B çıktı klinik bir küçülme tahmini değildir.

Klinik geçerlilik için aynı kişilerdeki protokole uygun görüntüler, moleküler veriler, tedavi, takip görüntüleri, ciddi yan etkiler ve tedavi süresiyle dış değerlendirme gerekir. Tedaviler arası kişisel fayda iddiası için tedavi karşılaştırmasına uygun bir çalışma tasarımı gerekir.

- [Minchinton ve Tannock, Drug penetration in solid tumours](https://doi.org/10.1038/nrc1893)
- [Copeland ve ark., Drug-target residence time](https://doi.org/10.1038/nrd2082)
- [EMBL-EBI, AlphaFold2 girdileri ve çıktıları](https://www.ebi.ac.uk/training/online/courses/alphafold/inputs-and-outputs/alphafold-inputs-and-outputs-recap/)
