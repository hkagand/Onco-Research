# Araştırma asistanını çalıştırma

ZIP’i tamamen çıkarın. START.html dosya modunda MR ve RNA araçlarını doğrudan açar. Serbest soru için aşağıdaki yerel sunucu gerekir.

Docker ve isteğe bağlı PostgreSQL kurulumu için [Docker kılavuzunu](DOCKER_TR.md) açın.

**Mac’te sistem modeli.** macOS 26+, desteklenen bir Mac, açık ve hazır Apple Intelligence, Swift komut satırı araçları ve Python 3.9+ gerekir. Apple_Asistani_Ac.command dosyasını açın. Modelin dil desteği cihaz ayarlarına bağlıdır.

**Ollama seçeneği.** Ollama’yı kurup başlatın. Terminalde `ollama pull qwen3` ile modeli indirin. Mac’te Asistani_Ac.command dosyasını açın. Diğer platformlarda klasörde `python3 research_server.py` (Windows: `py research_server.py`) çalıştırın. İstenirse ONCO_MODEL kurulu başka bir yerel model adına ayarlanabilir.

**Deneyin.** Önce MR ve maskeyi açın veya gerçek örneği seçin. RNA modülüne uygun örnek yükleyin. Varsa yayılım simülasyonunu çalıştırın. Ardından “Kendi sorun” alanına “Maskenin şekli ne gösteriyor, paklitakselin proteine bağlanması ve ilaç yanıtı için hangi yayınlar var?” yazın. Cevaptaki kaynakları ve kullanılan araçları inceleyin.

**Akış.** Yerel API /api/answer soruyu modele yollar. İlk model çağrısı araçları ve izinli araştırma konusunu seçer. Sunucu MR ve RNA özetlerini, varsa hesaplanmış taşınım senaryosunu, kohort veya docking kayıtlarını getirir. Literatür aracı SQLite kaynaklarını ve Europe PMC yayın özetlerini, kimya aracı seçilmiş bileşiğin PubChem özelliklerini okuyabilir. İkinci model çağrısı soru ve kanıt kayıtlarından kaynak kimlikli bir yanıt oluşturur. Ölçüm satırları kaynak kaydından gösterilir. Harici sorgular yalnız önceden tanımlı konu veya bileşik adı taşır. Yeni dış kaynak erişilemezse durum gösterilir. Araçlar yerel HTTP API üzerinden çalışır.

**Okuma notu.** box_fill, işaretli voksel sayısının çevreleyen kutudaki voksel sayısına oranıdır. center_*_mm görüntü başlığındaki uzamsal dönüşüme göre ağırlık merkezidir. Bunlar anatomik tanı veya histoloji değildir. Taşınım doluluğu, varsayılan 1 µM dış başlangıç konsantrasyonu ve 1 µM Kd senaryosudur. Bu sistemde bireysel ilaç dozu, kişisel toksisite, ölçülmüş bağlanma afinitesi ve klinik fayda için doğrulanmış model bulunmamaktadır. MR ve RNA örneklerinin aynı kişiye ait olduğu varsayılmaz. Özetlerin dayanağını kaynaklardan kontrol edin.
