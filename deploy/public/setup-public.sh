#!/usr/bin/env bash
# Kapıyı (basic auth) kurar: rastgele parola üretir, Caddyfile'ı yazar, gate servisini başlatır.
#   deploy/public/setup-public.sh <kullanıcı-adı> <alan-adı>
# Örn: deploy/public/setup-public.sh samet lab.ornek.com
set -euo pipefail
cd "$(dirname "$0")/../.."
USER_NAME="${1:?kullanıcı adı gerekli}"; DOMAIN="${2:?alan adı gerekli}"
umask 077
[ -f deploy/public/.password ] || python3 -c "import secrets;print(secrets.token_urlsafe(18))" > deploy/public/.password
HASH=$(docker run --rm caddy:2.11.7 caddy hash-password --plaintext "$(cat deploy/public/.password)")
umask 022
sed -e "s|KULLANICI_ADI|$USER_NAME|" -e "s|HASH_BURAYA|$HASH|" deploy/public/Caddyfile.example > deploy/public/Caddyfile
[ -f .env ] || cp .env.example .env
grep -q '^EXFIL_PUBLIC_URL=' .env && sed -i.bak "s|^EXFIL_PUBLIC_URL=.*|EXFIL_PUBLIC_URL=https://$DOMAIN/x|" .env && rm -f .env.bak \
  || echo "EXFIL_PUBLIC_URL=https://$DOMAIN/x" >> .env
docker compose -f docker-compose.yml -f deploy/public/docker-compose.public.yml up -d --build
echo "Kapı hazır: http://127.0.0.1:${GATE_PORT:-18090}  kullanıcı: $USER_NAME  parola: deploy/public/.password"
