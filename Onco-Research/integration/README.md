# Onco Research dashboard entegrasyonu

## İlk toplantı demosu

Depo kökünde `python3 -m http.server 8768 --bind 127.0.0.1` çalıştırın.
Tarayıcıda `http://127.0.0.1:8768/integration/` adresini açın.
Ekran bir sentetik görüntü özeti ile gerçek, toplu GSE123845 araştırma
sonuçlarını gösterir. `preview-data.json` ilk veri sözleşmesidir.
Mühendislik ekibi önizlemeyi kendi istemcisinde aynı alanlardan oluşturabilir.
Iframe kullanılacaksa aynı dağıtım ortamında sunulan bu sayfayı hedefleyin.
Yerel 127.0.0.1 adresi yalnızca sunucunun çalıştığı cihazda erişilebilir.

## Toplantı terimlerinin projedeki karşılığı

| Terim | Onco Research için anlamı |
| --- | --- |
| Dashboard ve önizleme | Dashboard uygulamanın sonuç ekranı. Önizleme sentetik vakayla bu ekranı erkenden gösterir. |
| ML'i gömmek | Doğrulanmış hesaplamayı servis olarak çağırmak ve dönüşünü ekranda göstermek. Model eğitimi ayrı çalışır. |
| Mock veya dummy veri | Gerçek hasta olmadan ekranı ve veri akışını sınayan yapay kayıt. Aynı alan adları ve veri tipleri kullanılır. |
| PostgreSQL | Uygulamanın kayıtları tuttuğu ilişkisel veritabanı. İlk statik demoda gerekli değil. |
| Excel ile beslemek | Excel'i bir defa veya düzenli aralıklarla kontrol edip uygun satırları içeri aktarmak. Senaryo takip Excel'i bir hasta tablosu olarak kullanılmaz. |
| Job | Dosya denetimi veya hacim hesabı gibi uzun işlemi arka planda çalıştıran iş. Ekran bekliyor, çalışıyor, tamamlandı veya hata durumunu gösterir. |
| Database stream | Kayıt değişikliklerini sürekli ileten akış veya toplantıda kullanılan genel veri akışı ifadesi. Burada başlangıçta periyodik sorgu yeterli. |
| Docker | Uygulama ve bağımlılıklarını tekrarlanabilir biçimde çalıştıran konteyner. PostgreSQL özel ağda kalabilir. |
| Public veya açık DB | Açık veri seti, dış ağdan erişilebilir sunucu ya da izin verilen bir okuma bağlantısı anlamına gelebilir. Ekipten hangisinin kastedildiğini teyit edin. |
| Oppy, QNN, SSA, X kodu | Toplantı notunda kesin tanımları yok. Tam ürün adı, bağlantısı ve çalışır örnek istenmeli. |
| Dikey domain | Genel asistan içinde Onco Research gibi belirli bir alanın veri ve görevlerine odaklanan modül. |

## Kurum içi entegrasyon sırası

1. Ana uygulamanın ekibi JSON alanlarını ve görünecek kartları kabul eder.
2. Sentetik demo hedef uygulamanın test ortamında açılır. Boş girdi ve
   uyumsuz maske durumları da ekranda kontrol edilir.
3. Kalıcı vaka kayıtları gerekirse kurum içi PostgreSQL eklenir. Tarayıcı
   ve asistan, erişim denetimi olan backend API üzerinden çalışır.
   Uygulama için gerekli en dar okuma yetkisi kullanılır.
4. MR işlemleri uzun sürüyorsa job kuyruğu eklenir. Gerçek araştırma
   verisiyle geçiş, kurumun onayladığı ortamda yapılır.
5. Klinik sıralama ancak ayrı doğrulama tamamlandığında değerlendirilir.

Hedef uygulamanın deposu, ortamı ve API sözleşmesi bu çalışma alanında
bulunmadığından önizleme Onco Research deposunda yerel olarak teslim edildi.
