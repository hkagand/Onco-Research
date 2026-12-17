# Meme DCE-MR bölütlemesi

Bu araştırma modeli Zhang, Saha, Zhu ve Mazurowski'nin yayımladığı 3B ağlar ve ağırlıklarla çalışır. Kontrast öncesi ve erken kontrast sonrası fazları, bunların farkını ve ağın ürettiği meme sınırını kullanır.

- [Makale](https://pubmed.ncbi.nlm.nih.gov/30130181/)
- [Kaynak kod ve ağırlıklar](https://github.com/MaciejMazurowski/mri-breast-tumor-segmentation)
- Ağ tanımı ve üç ağırlık dosyası `duke/` altında bulunur. Kaynak lisans metni aynı klasördedir. Duke bileşeni ticari olmayan araştırma için sağlanmıştır. [Kaynak lisansı](duke/LICENSE)
- Bu uyarlama yerelde PyTorch ile çalışır. DICOM ana fazı varsa önce yerel NIfTI dönüşümünden geçer. İkinci faz NIfTI olarak yüklenir. Ağ için görüntü eksenleri LPS sırasına çevrilir, çıktı kaynak MR'ın fiziksel gridine döndürülür.
- Sunucu geçerli NIfTI birimlerini, şekli ve fiziksel gridi kontrol eder. Aynı çekime ve vakaya ait doğru fazları kullanıcı seçer. Model taslağı mor renkli 2B ve 3B görünümlerde gösterilir.
- Klinik kullanılabilirlik için bağımsız hasta gruplarında uzman maskeleri ve modelin çalıştığı protokollerle değerlendirme gerekir. Modelin aday alan üretmemesi klinik dışlama sağlamaz.
