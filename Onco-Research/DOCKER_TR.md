# Onco Research’i Docker ile açma

## 1. Uygulamayı başlatın

1. ZIP dosyasını çıkarın. Terminali içteki `Onco-Research` klasöründe açın. Bu klasörde `compose.yaml` ve `Onco_Research_Pilot.html` bulunur.
2. Docker Desktop’ı kurup açın. Apple Silicon Mac için Apple çipli sürümü seçin. [Docker Desktop for Mac](https://docs.docker.com/desktop/setup/install/mac-install/)
3. Terminalde aşağıdaki komutu çalıştırın.

```sh
docker compose up --build -d
docker compose ps
```

4. Tarayıcıda [Onco Research’ü açın](http://127.0.0.1:8080/Onco_Research_Pilot.html). İlk kurulum PyTorch ve görüntü dönüştürücüsünü indirir. İlk kontrolü uygulamadaki araştırma örneğiyle yapın.

Bu kurulum görüntüleme, 3B inceleme, RNA araçları, taşınım senaryosu ve yayın aramasını açar. Otomatik MR bölütleme, paketteki modellerin desteklediği çekim türleriyle sınırlıdır. Uygulama yalnız bu bilgisayardan erişilecek şekilde açılır.

## 2. Serbest soru alanı için yerel dil modelini ekleyin

Aşağıdaki komutlar Ollama'yı başlatır ve ilk kullanım için Qwen3 4B ağırlıklarını indirir. Ağır bir MR analizi sırasında model de çalışırsa işlem süresi artabilir. Mac’te bu Docker kurulumu CPU kullanır.

```sh
docker compose -f compose.yaml -f compose.ollama.yaml up -d
docker compose -f compose.yaml -f compose.ollama.yaml exec ollama ollama pull qwen3:4b
docker compose -f compose.yaml -f compose.ollama.yaml exec ollama ollama list
```

Uygulamada serbest soru alanına “İşaretli bölgenin hacmi ne ve bununla ilgili hangi araştırma sonuçları var?” yazabilirsiniz. Qwen3 yerelde araç ve kaynak kimliği seçer. Uygulama seçilen kayıtlardaki ölçümleri ve atıfları gösterir. MR bölütleme, RNA modelleri ve taşınım çözücüsü kendi yöntemleriyle çalışır.

Başka bir yerel model test etmek için Ollama’da ağırlıkları indirin ve `.env` dosyasına `ONCO_MODEL` değerini yazın. Modelin Ollama’da yapılandırılmış JSON yanıtı üretebilmesi gerekir. Ardından aynı Compose komutuyla uygulamayı yeniden başlatın. Model adı değişikliği klinik doğrulama sağlamaz. Bu paketin ayarında MedGemma yer almaz.

## 3. İhtiyaç varsa PostgreSQL ekleyin

Tek bilgisayarda araştırma örneklerini açmak için ayrı veritabanı gerekmiyor. Uygulama yayın aramalarından gelen kayıtları varsayılan olarak SQLite’ta tutar. SQLite, uygulamanın yanında başka bir servis açmadan kalıcı kayıt tutar.

PostgreSQL seçeneği aynı yayın önbelleğini ayrı bir serviste saklar. Ortak bir yayın arşivi kurmayı veya kurumsal bir sisteme bağlanmayı planladığınızda bu seçeneğin altyapısı işe yarar. Bu sürüm MR dosyalarını, RNA dosyalarını, serbest soruları ve hasta kayıtlarını PostgreSQL’e yazmaz. SQLite’taki önceki arşiv korunur ve PostgreSQL yayın arşivi ilk sorgudan itibaren yeni kayıtlarla doldurulur.

`.env` henüz yoksa aşağıdaki komut yeni bir parola üretip yazar. Dosya zaten varsa `ONCO_POSTGRES_PASSWORD` ayarını mevcut dosyaya ekleyin. Bu dosyayı GitHub’a yüklemeyin.

```sh
[ -e .env ] || (umask 077 && printf 'ONCO_POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env)
docker compose -f compose.yaml -f compose.postgres.yaml -f compose.ollama.yaml up -d
```

Yalnız PostgreSQL eklemek istiyorsanız komuttan `-f compose.ollama.yaml` bölümünü çıkarın. Uygulama dahili ağdaki `db:5432` adresine bağlıdır. Ollama aynı ağda `ollama:11434` adresindedir. Bu iki servisin portu Mac'e açılmaz.

Yayın aramasını çalıştırdıktan sonra PostgreSQL’deki yayın sayısını kontrol edebilirsiniz. Canlı kaynak ulaşılamazsa ilk aramada sayı sıfır kalabilir.

```sh
docker compose -f compose.yaml -f compose.postgres.yaml exec db \
  psql -U onco -d onco -c 'SELECT count(*) FROM publications;'
```

## 4. Hangi kaynak nasıl bağlı?

**API**, belirli bir veri hizmetine sorgu gönderen bağlantıdır. **MCP**, asistanın hangi araçlara erişebileceğini ve onları nasıl çağıracağını tanımlayan ortak protokoldür. Uygulama asistanın isteğini HTTP ile alır, Ollama’dan araç seçimi ister ve Onco’nun kendi MCP süreci üzerinden izinli araçları çağırır.

| Kaynak | Paketteki bağlantı | Kaynak |
| --- | --- | --- |
| Europe PMC ve PubMed | Yerel MCP **literature** aracı, Europe PMC REST ve gerekirse NCBI E-utilities’e katalogdaki konuyla sorgu gönderir. | [Europe PMC](https://europepmc.org/RestfulWebService) · [NCBI](https://www.ncbi.nlm.nih.gov/books/NBK25501/) |
| PubChem | Bileşik seçimi sonrası yerel MCP **compound_structure** aracı, PUG REST üzerinden kayıtlı kimlik ve kimyasal özellikleri sorgular. | [PubChem PUG REST](https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest) |
| RCSB PDB | Yerel MCP **protein_references** aracı, paketteki deneysel yapı referanslarını getirir. RCSB’nin resmi beta MCP hizmeti ayrı bir bağlantı olarak mevcut. | [RCSB Beta MCP](https://www.rcsb.org/news/6acfa3d74ec37840b7ddf62e) |
| ClinicalTrials.gov | Uygulamanın **/api/trials** uç noktası, kurumun REST API’sine tanımlı hastalık ve varyant sorgusu gönderir. | [ClinicalTrials.gov API](https://clinicaltrials.gov/data-about-studies/learn-about-api) |
| GDSC2, CTRPv2 ve DepMap | Yerel MCP araçları sürümlenmiş araştırma sonuçlarını ve kayıtlı hücre hattı referanslarını okur. | [GDSC](https://www.cancerrxgene.org/) · [DepMap](https://depmap.org/portal/download/all/) · [CTRP](https://portals.broadinstitute.org/ctrp/) |

Kaynak tabloları model eğitiminin girdileridir. Bir veritabanına veya API’ye bağlanmak tek başına bilimsel modeli yeniden eğitmez. Yeni yayınlar arşive eklenir ve kanıtları incelemek için kullanılır.

## 5. Kapatma ve hata kontrolü

```sh
docker compose logs --tail=60 app
```

Kapatmak için başlatırken kullandığınız `-f` seçeneklerini koruyarak `up -d` yerine `down` yazın. Yayın arşivi ve model ağırlıkları Docker volume’larında kalır. `down -v` bu volume’ları siler.

Docker bağlantı hatasında Docker Desktop’ın çalıştığından emin olun. Tarayıcı için tam `127.0.0.1` adresini kullanın. Asistan modeli bulamıyorsa Ollama’da indirilen model adını ve `ONCO_MODEL` ayarını kontrol edin.

Bu paket yerel araştırma kullanımı için hazırlandı. Yayın araması, MR ölçümü ve taşınım senaryoları bireysel tedavi seçimi veya doz için doğrulama sağlamaz.
