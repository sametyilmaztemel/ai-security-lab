# Sunucuda yayınlama

Varsayılan kurulum yalnızca kendi makinende, `127.0.0.1` üzerinde çalışır. Ortamı bir sunucuda çalıştırıp
tarayıcıdan bir alan adıyla açmak istersen bu belgeyi izle.

> **Uyarı.** Bu ortam kasıtlı olarak zafiyetlidir ve model uç noktası CPU'yu tüketebilir. Kimlik doğrulaması
> olmadan internete açma. Aynı sunucuda başka servisler varsa lab'leri ayrı bir kullanıcı ya da makinede
> çalıştırmayı düşün.

## Mimari

```
tarayıcı ──HTTPS──▶ Cloudflare ──tünel──▶ tunnel ──▶ gate (Caddy, basic auth)
                                                      ├── /x/*  ──▶ exfil (sahte saldırgan sunucusu)
                                                      └── /*    ──▶ labs  (portal) ──▶ ollama
```

- **gate:** Caddy. Tek kullanıcı adı ve parola ile basic auth uygular. Sahte saldırgan sunucusunu aynı alan
  adının `/x/` yolu altında sunar; böylece ikinci bir alan adına gerek kalmaz.
- **tunnel:** Cloudflare Tunnel connector'ı. Sunucuda hiçbir port internete açılmaz; bağlantı içeriden dışarı kurulur.
- Lab 02'nin savunma modu `img-src 'none'` CSP'si kullanır; saldırgan sunucusu aynı alan adında olsa bile
  savunma modunda görsel yüklenmez.

## 1. Kapıyı kur

```bash
git clone https://github.com/sametyilmaztemel/ai-security-lab.git
cd ai-security-lab
./setup.sh                                   # önce normal kurulum
deploy/public/setup-public.sh samet lab.ornek.com
cat deploy/public/.password                  # üretilen parola
curl -u samet:$(cat deploy/public/.password) http://127.0.0.1:18090/health
```

Script rastgele bir parola üretir, `deploy/public/Caddyfile` dosyasını yazar, `.env` içine
`EXFIL_PUBLIC_URL=https://lab.ornek.com/x` ekler ve `gate` servisini başlatır. Parola ve Caddyfile
`.gitignore` içindedir.

Sunucuda 8080 ya da 9999 başka bir servis tarafından kullanılıyorsa `.env` içinde `LAB_PORT=18080` gibi
bir değer ver; kapı lab'lere Docker ağı üzerinden ulaştığı için bu portlar dışarıya gerekmez.

## 2. Alan adını bağla (Cloudflare Tunnel)

Alan adı Cloudflare'de olmalı. Sunucuda `cloudflared` kurulu olmalı.

```bash
cloudflared tunnel login                      # tarayıcıda alan adını seç
cloudflared tunnel create aisec-lab
ID=$(cloudflared tunnel list -o json | python3 -c "import json,sys;print([t['id'] for t in json.load(sys.stdin) if t['name']=='aisec-lab'][0])")
mkdir -p deploy/public/cloudflared
cp ~/.cloudflared/$ID.json deploy/public/cloudflared/creds.json
cat > deploy/public/cloudflared/config.yml <<CFG
tunnel: $ID
credentials-file: /etc/cloudflared/creds.json
ingress:
  - hostname: lab.ornek.com
    service: http://gate:80
  - service: http_status:404
CFG
cloudflared tunnel route dns aisec-lab lab.ornek.com
docker compose -f docker-compose.yml -f deploy/public/docker-compose.public.yml --profile tunnel up -d
```

Kontrol:

```bash
curl -s -o /dev/null -w '%{http_code}\n' https://lab.ornek.com/               # 401
curl -s -u samet:$(cat deploy/public/.password) https://lab.ornek.com/health  # {"ok":true,...}
```

`~/.cloudflared/cert.pem` hesabında tünel ve DNS yönetme yetkisi taşır; tünel kurulduktan sonra gerekmez,
silebilirsin.

## Cloudflare kullanmıyorsan

`gate` servisi `127.0.0.1:18090` üzerinde dinler. Önüne kendi ters vekil sunucunu (Caddy, nginx, Traefik)
TLS ile koyman yeterli. Tailscale kullanıyorsan `tailscale serve 18090` ile yalnızca kendi ağından da
erişebilirsin.

## Kapatma ve kaldırma

```bash
docker compose -f docker-compose.yml -f deploy/public/docker-compose.public.yml stop tunnel   # yalnızca dış erişim
docker compose -f docker-compose.yml -f deploy/public/docker-compose.public.yml down          # her şey
cloudflared tunnel delete aisec-lab                                                             # tüneli sil
```

DNS'teki CNAME kaydını Cloudflare panelinden silmeyi unutma.

## Portal girişi ve önündeki kapı

Portalın kendi girişi (`LAB_USER` / `LAB_PASSWORD`, varsayılan `ogrenci` / `aisec2026`) yerel kurulum içindir.
Önüne Caddy gibi kendi basic auth kapısını koyduğunda tarayıcı kapının kimlik bilgisini portala da gönderir; iki
girişin çakışmaması için `.env` içinde `LAB_PASSWORD=` (boş) ile portal girişini kapat.

## Online sınıf: herkes tarayıcıdan, kurulum yok

Katılımcıların Docker kurmadan aynı sunucuyu kullanması için `.env` içine:

```bash
MULTI_USER=1          # her tarayıcıya ayrı oturum: wiki, giden kutusu, eğitim verisi, hafıza, MCP durumu, kurallar, olay logu
DEFAULT_LLM_MODE=naive  # herkes simülasyon modunda başlar; sunucu CPU'su yetmez
```

Kapıya ikinci bir kullanıcı ekle (katılımcılar için ortak parola):

```
basic_auth {
	samet  <yönetici-hash>
	katilimci <katılımcı-hash>
}
```

Oturum kimliği `sid` çerezinde tutulur; saldırgan logu (`/x/_log`) da yalnızca o tarayıcının isteklerini gösterir. Aynı anda
en fazla `MAX_JOBS` (varsayılan 8) terminal işi çalışır, her katılımcının aynı anda bir işi olabilir. Katılımcı gerçek modele
geçerse istekler sırayla işlenir ve yavaşlar; kalabalık sınıfta simülasyon modunda kalınması önerilir.

## Kalabalık bir sınıf için

CPU'da 3B'lik bir model çağrı başına birkaç saniye sürer ve istekleri sırayla işler. 20–50 kişinin aynı anda
kullanacağı tek bir sunucu için:

- `LLM_MODE=naive` ile çalıştır (anında ve deterministik), ya da
- GPU'lu bir makine ya da OpenAI uyumlu bir API kullan (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`).

Wiki (Lab 02) ve giden kutusu (Lab 06) tüm kullanıcılar arasında ortaktır; herkesin kendi ortamını
istiyorsan katılımcıların lab'i kendi makinelerine kurması daha iyi sonuç verir.
