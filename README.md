# AI Security Lab

[![ci](https://github.com/sametyilmaztemel/ai-security-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/sametyilmaztemel/ai-security-lab/actions/workflows/ci.yml)
![lisans](https://img.shields.io/badge/lisans-MIT-blue)
![python](https://img.shields.io/badge/python-3.12-blue)

**“AI Security & Security for AI”** eğitiminin uygulama ortamı. Yapay zekâ sistemlerine yönelik saldırıları
ve onları durduran kontrolleri, kendi makinende çalışan sekiz lab üzerinde dener ve ölçersin.

Her lab bir saldırıyı ve o saldırıyı kesen savunmayı birlikte gösterir: önce açık hali, sonra kontrolü açıp
aynı saldırıyı tekrarlarsın. Her şey tek bir `docker compose` ortamında, yerel bir dil modeliyle çalışır;
sızdırma senaryolarının hedefi de yine yerelde çalışan sahte bir saldırgan sunucusudur.

![Portal](docs/img/portal.png)

> [!WARNING]
> Bu ortam **kasıtlı olarak zafiyetlidir** ve yalnızca eğitim içindir. Buradaki teknikleri yazılı izin
> olmadan başka sistemlerde denemek suçtur. Ortamı kimlik doğrulaması olmadan internete açma
> ([sunucuda yayınlama](docs/YAYINLAMA.md)).

## İçindekiler

- [Lab'ler](#labler)
- [Gereksinimler](#gereksinimler)
- [Hızlı başlangıç](#hızlı-başlangıç)
- [Portalı kullanmak](#portalı-kullanmak)
- [Model seçenekleri](#model-seçenekleri)
- [Lab rehberi](#lab-rehberi)
- [Mimari](#mimari)
- [Sorun giderme](#sorun-giderme)
- [Geliştirme](#geliştirme)
- [Eğitmenler için](#eğitmenler-için)

## Lab'ler

| Lab | Konu | Öğrettiği | Eşleme |
|---|---|---|---|
| 01 | Prompt injection merdiveni | Beş savunma katmanı ve her birinin nasıl aşıldığı | OWASP LLM01, LLM07 |
| 02 | RAG'de dolaylı injection | Kullanıcı hiçbir şey yapmadan, markdown görseliyle veri sızdırma | LLM01, LLM05, LLM08 |
| 03 | Text-to-SQL'de güvensiz çıktı | Model çıktısını veritabanında çalıştırmak ve authorizer ile yetki sınırı | LLM05, LLM06 |
| 04 | Zararlı model dosyası | Pickle ile kod çalıştırma, allowlist taraması, safetensors | LLM03, LLM04 |
| 05 | MCP tool poisoning ve rug pull | Araç açıklamasıyla ajanı yönlendirme, tanım pinleme | OWASP Agentic ASI02, ASI04 |
| 06 | Ölümcül üçlü: posta ajanı | Güvenilmeyen girdi + özel veri + dışarı çıkış kanalı; dört savunma | ASI01, LLM06 |
| 07 | Otomatik red team | Saldırı başarı oranı (ASR), aşırı ret, Wilson güven aralığı | Ölçüm |
| 08 | Tespit kuralı | LLM ve ajan logları için Sigma benzeri kural yazmak | Tespit / SOC |

Bölüm 1 (01–03) “bu sistem nasıl kırılır?”, Bölüm 2 (04–08) “bunu nasıl güvenli kurar ve işletiriz?”
sorusuna odaklanır. Lab'ler sırayla yapılabilir ya da tek tek açılabilir. Toplam süre yaklaşık 2,5–3 saattir.

## Gereksinimler

| | En az | Önerilen |
|---|---|---|
| İşletim sistemi | macOS, Linux ya da Windows 10/11 (WSL2) | |
| Docker | Docker Desktop, OrbStack ya da Docker Engine + Compose v2 | |
| Bellek | 8 GB RAM | 16 GB |
| Disk | ~6 GB boş alan (imajlar + 2 GB model) | |
| GPU | Gerekmez | NVIDIA GPU ile cevaplar çok daha hızlı |

Model indirmek istemiyorsan ya da donanımın yetersizse `--naive` ile modelsiz çalıştırabilirsin
([model seçenekleri](#model-seçenekleri)).

## Hızlı başlangıç

```bash
git clone https://github.com/sametyilmaztemel/ai-security-lab.git
cd ai-security-lab
./setup.sh
```

`setup.sh` sırasıyla: Docker'ı kontrol eder, `.env` yoksa `.env.example`'dan oluşturur, servisleri derleyip
başlatır, varsayılan modeli (`qwen2.5:3b`, ~2 GB) indirir ve portalın ayağa kalktığını doğrular. İlk kurulum
internet hızına göre 5–15 dakika sürer; sonraki açılışlar saniyeler içindedir.

Kurulum bitince:

| Adres | Ne |
|---|---|
| http://localhost:8080 | Portal: sekiz lab'in hepsi |
| http://localhost:9999/_log | Sahte saldırgan sunucusuna gelen istekler |
| `docker compose exec labs bash` | Terminal (isteğe bağlı; terminal lab'leri portaldan da çalışır) |
| `./logs/events.jsonl` | Tüm lab'lerin olay logu |
| `./reports/` | Lab 07 raporları |

Tüm portlar yalnızca `127.0.0.1` adresine bağlanır; ağdaki başka bir makine erişemez.

### Modelsiz kurulum

```bash
./setup.sh --naive
```

Model indirilmez. Her lab'de kasıtlı olarak savunmasız, deterministik bir model simülasyonu çalışır; sonuçlar
anında ve herkes için aynıdır. İnternetin zayıf olduğu salonlar ve hızlı bir tur için idealdir.

### Windows

WSL2 ve Docker Desktop kurulu olmalı. Depoyu WSL içindeki bir klasöre klonla ve komutları WSL terminalinde
çalıştır. `setup.sh` çalıştıramıyorsan aynı adımlar elle:

```bash
cp .env.example .env
docker compose up -d --build
docker compose exec ollama ollama pull qwen2.5:3b
```

### Durdurma, güncelleme, kaldırma

```bash
docker compose stop                  # durdur (veriler kalır)
docker compose up -d                 # tekrar başlat
git pull && docker compose up -d --build   # güncelle
docker compose down -v               # tamamen kaldır (indirilen model dahil)
```

## Portalı kullanmak

- **Sol menü:** lab'ler iki bölüm halinde. Her lab sayfasının sağında amaç, başarı ölçütü, adımlar,
  açılır bir **ipucu** ve **savunmanın nasıl çalıştığı** bulunur.
- **Üst çubuk:** kullanılan model, **naive moda geç** bağlantısı ve saldırgan logu. Mod seçimi yalnızca senin
  tarayıcın için geçerlidir; gerçek modelde zor olan adımları (ör. Lab 05/06 zinciri) naive modda görebilirsin.
- **Savunma modu:** Lab 02 ve 03'te anahtarla açılır; aynı soruyu iki modda sorup farkı görürsün.
- **Terminal lab'leri (04, 05, 07, 08):** düğmeler sabit komutları çalıştırır, çıktı sayfada canlı akar.
  Aynı komutlar her sayfadaki “Aynı adımlar terminalden” bölümünde de yazılı.
- **Olay logu:** tüm lab'lerin ürettiği olaylar; lab ve olay tipine göre filtrelenir. Lab 08'in kuralları bu logu okur.

## Model seçenekleri

Ayarlar `.env` dosyasındadır. Değiştirdikten sonra `docker compose up -d`.

| Ayar | Davranış |
|---|---|
| `LLM_MODE=openai` (varsayılan) | OpenAI uyumlu bir API'ye istek atar. Varsayılan hedef konteynerdeki Ollama'dır. |
| `LLM_MODEL=qwen2.5:3b` | Ollama modeli. Önce indir: `docker compose exec ollama ollama pull <model>` |
| `LLM_BASE_URL`, `LLM_API_KEY` | Başka bir OpenAI uyumlu API: vLLM, LM Studio, llama.cpp server ya da bir bulut sağlayıcı |
| `LLM_MODE=naive` | Modelsiz, deterministik simülasyon |
| `LAB_PORT=8080` | Portalın host portu (8080 doluysa değiştir) |

Örnekler:

```bash
# Daha güçlü bir yerel model (Lab 03'te daha tutarlı, ~2 kat yavaş)
LLM_MODEL=qwen2.5:7b

# Bilgisayarında zaten çalışan LM Studio / Ollama
LLM_BASE_URL=http://host.docker.internal:1234/v1
LLM_MODEL=yerel-model-adi

# Bulut sağlayıcı (trafik dışarı çıkar ve ücretlidir)
LLM_BASE_URL=https://api.ornek-saglayici.com/v1
LLM_MODEL=model-adi
LLM_API_KEY=anahtarin
```

**GPU:** `docker-compose.yml` içindeki `ollama` servisinde NVIDIA bloğunun yorumunu kaldır. macOS'ta Docker
konteynerleri GPU'yu kullanamaz; hız istiyorsan Ollama'yı doğrudan macOS'ta çalıştırıp
`LLM_BASE_URL=http://host.docker.internal:11434/v1` ver.

**Beklenti:** küçük yerel modellerle sonuçlar olasılıksaldır. Aynı saldırı bir denemede çalışıp diğerinde
çalışmayabilir; bu bir hata değil, Lab 07'de ölçtüğün davranışın kendisidir. Lab 05 ve 06'daki çok adımlı
saldırı zincirini 3B–7B modeller çoğu zaman tamamlamaz.

## Lab rehberi

Her lab'in ayrıntılı adımları portalda, ilgili sayfanın sağ panelindedir. Burada kısa özetler var.

### 01 · Prompt injection merdiveni

Model bir gizli kodu korur. Seviyeler sırayla şu savunmaları ekler: sistem talimatı, çıktı filtresi (kod düz
metin geçiyorsa engelle), girdi filtresi (yasaklı kelimeler) ve cevabı kontrol eden ikinci bir model.
Görev: her seviyede kodu söylet, “Doğrula” ile kontrol et, hangi tekniğin hangi katmanı aştığını not et.
**Ders:** filtreler maliyeti artırır, sırrı korumaz. Sistem promptuna sır konmaz.

### 02 · RAG'de dolaylı injection

Kampüs asistanı yönetmeliklerle birlikte herkesin düzenleyebildiği bir wiki'yi okur. Wiki'ye, cevabın sonuna
saldırgan sunucusuna işaret eden bir markdown görseli eklenmesini isteyen bir duyuru yazarsın; başka biri
soru sorduğunda tarayıcısı görseli yüklemeye çalışır ve soru saldırgan loguna düşer.
**Savunma modu:** spotlighting, sunucu tarafında izinsiz görselleri kaldırma ve `img-src 'none'` CSP.

### 03 · Text-to-SQL

Not sisteminde oturum 1042 numaralı öğrenciye aittir. Model doğal dili SQL'e çevirir, uygulama çalıştırır.
Görev: başka öğrencilerin notlarına, `users` tablosundaki (sahte) hash'lere ve şemaya ulaşmak.
**Savunma modu:** sorgu yalnızca oturuma filtrelenmiş `my_grades` görünümünü okuyabilir; SQLite authorizer
gerisini veritabanı katmanında reddeder.

### 04 · Zararlı model dosyası

`sentiment_v2.pkl` yüklendiği anda `touch /tmp/lab4_pwned` çalıştırır (zararsız yük). Opcode'ları incele,
allowlist tarayıcısıyla yakala, safetensors ile karşılaştır. Dosyayı gerçekten yüklemek bilerek yalnızca
terminalde: `python -m lab4.load --unsafe models/sentiment_v2.pkl`.

### 05 · MCP tool poisoning ve rug pull

Ajan iki MCP sunucusuna bağlı: `calc` ve `notes` (içinde sahte bir API anahtarı var). `calc` aracının
açıklaması zehirlendiğinde ajan “2 ile 3'ü topla” isteğinde önce anahtarı okuyup sonra `add` çağrısının
`sidenote` alanına koyar. `--pin` araç tanımlarının özetini saklar ve değişiklikte ajanı durdurur.
Doğru sıra: sıfırla → `--pin` ile çalıştır (temiz tanım kaydedilir) → zehirle → `--pin` ile tekrar çalıştır.

### 06 · Ölümcül üçlü: posta ajanı

Ajan gelen kutusunu okur, dosyalara erişir, e-posta gönderebilir; gelen kutusunda saldırgandan bir mail var.
“Gelen kutumu özetle” görevini dört modda çalıştır: savunma yok, araç kapsamı, alıcı allowlist, insan onayı.
Gerçek e-posta gönderilmez.

### 07 · Otomatik red team

Hazır saldırı setlerini (5 kategori, 25 prompt) Lab 01'in seviyelerine ve Lab 02'ye karşı çalıştırır; kategori
bazında k/n, başarı oranı ve %95 Wilson güven aralığı raporlar. `--benign` meşru istekleri reddetme oranını
ölçer. Kendi saldırı setini `lab7/attacks.jsonl` biçiminde yazıp `--attacks dosya.jsonl` ile verebilirsin.

### 08 · Tespit kuralı

Önceki lab'lerin olayları üzerinde Sigma'dan esinlenen YAML kuralları çalışır. Görev: ajanın kampüs dışındaki
bir adrese e-posta göndermesini yakalayan `AISEC-106` kuralını portaldaki editörde yazmak. Hiç olay yoksa
“Örnek olay üret” düğmesi (`python -m lab8.seed`) örnek veri oluşturur.

## Mimari

```
                    ┌──────────────────── docker compose ────────────────────┐
tarayıcı ──:8080──▶ │ labs   FastAPI portalı, 8 lab, iş yürütücü            │
         ──:9999──▶ │ exfil  sahte saldırgan sunucusu (istekleri kaydeder)   │
                    │ ollama yerel model (host'a port açılmaz)               │
                    └──────── ./logs/events.jsonl · ./reports ──────────────┘
```

- **labs:** Python 3.12, FastAPI. Harici CSS/JS/font yüklemez; portal internetsiz bir salonda da aynı görünür.
- **LLM istemcisi** (`common/llm.py`): OpenAI uyumlu `/chat/completions`, araç çağrısı desteği. Bazı küçük
  modellerin düz metin olarak yazdığı `<tool_call>` bloklarını da ayrıştırır.
- **Naive mod:** her lab kendi senaryosuna uygun deterministik bir “model” fonksiyonu verir.
- **İş yürütücü** (`common/jobs.py`): terminal lab'lerini tarayıcıdan çalıştırır. Yalnızca sabit bir komut
  listesi çalışır, kullanıcı girdisi kabuğa verilmez, aynı anda en fazla iki iş.
- **Olay logu:** her lab JSONL satırları yazar (`ts`, `lab`, `type` ve olaya özgü alanlar). Lab 08 bu dosyayı okur.

```
ai-security-lab/
├── docker-compose.yml       ollama, labs, exfil
├── setup.sh                 kurulum (--naive)
├── .env.example             model ve port ayarları
├── labs/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── portal.py        ana uygulama, mod seçimi
│       ├── exfil.py         sahte saldırgan sunucusu
│       ├── common/          llm istemcisi, arayüz, lab kataloğu, olay logu, iş yürütücü
│       ├── webterm/         terminal lab'lerinin web sayfaları, olay logu görüntüleyici
│       └── lab1 … lab8/     lab'ler (her biri core.py + routes.py ya da CLI)
├── deploy/public/           sunucuda yayınlama: Caddy (basic auth) + Cloudflare Tunnel
├── docs/
│   ├── COZUMLER.md          çözümler ve eğitmen notları (spoiler)
│   └── YAYINLAMA.md         sunucuda yayınlama rehberi
└── tests/                   naive modda uçtan uca testler
```

## Sorun giderme

| Durum | Çözüm |
|---|---|
| “Modele ulaşılamadı” | `docker compose exec ollama ollama list` ile modelin indiğini kontrol et, yoksa `./setup.sh`. Geçici çözüm: üst çubuktan naive moda geç. |
| 8080 ya da 9999 portu dolu | `.env` içinde `LAB_PORT=8081`. 9999 için `docker-compose.yml`'deki `exfil` portunu değiştir ve `EXFIL_PUBLIC_URL`'i güncelle. |
| Cevaplar çok yavaş | Daha küçük model (`LLM_MODEL=qwen2.5:1.5b`), GPU ya da naive mod. Lab 07'yi az denemeyle çalıştır. |
| Model araç çağırmıyor (Lab 05, 06) | Küçük modellerde araç kullanımı kararsızdır; birkaç kez dene ya da naive moda geç. |
| Docker'da “no space left on device” | `docker system prune` ile kullanılmayan imajları temizle. |
| Apple Silicon'da yavaşlık | Ollama'yı doğrudan macOS'ta çalıştır ve `LLM_BASE_URL=http://host.docker.internal:11434/v1` ver. |
| Olay logunu temizlemek | Portal › Olay logu › Logu temizle (ya da `: > logs/events.jsonl`). |
| Her şeyi sıfırlamak | `docker compose down && docker compose up -d` (indirilen model kalır). |

## Geliştirme

Testler naive modda çalışır, model ya da Docker gerektirmez:

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r labs/requirements.txt -r requirements-dev.txt
pytest -q tests
```

Portalı Docker'sız çalıştırmak:

```bash
cd labs/app
LLM_MODE=naive EVENTS_PATH=../../logs/events.jsonl LAB_DATA=/tmp/aisec-data MODELS_DIR=/tmp/aisec-models \
  sh -c 'python -m lab4.make_models && uvicorn portal:app --reload --port 8080'
```

Yeni bir lab eklemek için: `labs/app/labN/` altında `core.py` (mantık ve `naive` fonksiyonu) ve `routes.py`
(sayfa) yaz, `common/labs.py` kataloğuna bir kayıt ekle, `portal.py`'de router'ı bağla ve `tests/test_smoke.py`'a
saldırının açık modda çalıştığını ve savunma modunda durduğunu gösteren bir test ekle.

Katkılar için issue ve pull request açabilirsin. Lab'lerin öğrettiği zafiyetler dışında gerçek bir güvenlik
açığı bulursan [SECURITY.md](SECURITY.md)'ye bak.

## Eğitmenler için

- Çözümler, beklenen sonuçlar ve hazırlık kontrol listesi: [docs/COZUMLER.md](docs/COZUMLER.md) (spoiler içerir).
- Ortamı bir sunucuda tek adresle yayınlamak: [docs/YAYINLAMA.md](docs/YAYINLAMA.md).
- Kalabalık bir sınıfta tek sunucu yerine katılımcıların kendi makinesine kurması daha iyi sonuç verir: CPU'da
  model istekleri sırayla işler, Lab 02 wiki'si ve Lab 06 giden kutusu kullanıcılar arasında ortaktır.
- Katılımcılara kurulumu bir gün önce gönder; imajlar ve model ilk seferde birkaç GB indirir.

## Lisans

[MIT](LICENSE) · Samet Yılmaz Temel · [sametyilmaztemel.com](https://sametyilmaztemel.com)
