#!/usr/bin/env bash
# AI Security Lab kurulumu: servisleri derler ve başlatır, modeli indirir, sağlık kontrolü yapar.
#   ./setup.sh           varsayılan: yerel model (qwen2.5:3b) ile
#   ./setup.sh --naive   model indirmeden, deterministik simülasyonla
set -euo pipefail
cd "$(dirname "$0")"

command -v docker >/dev/null || { echo "Docker bulunamadı: https://docs.docker.com/get-docker/"; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "Docker Compose v2 gerekli (docker compose)."; exit 1; }
docker info >/dev/null 2>&1 || { echo "Docker çalışmıyor. Docker Desktop / OrbStack / dockerd'yi başlat."; exit 1; }

[ -f .env ] || cp .env.example .env
if [ "${1:-}" = "--naive" ]; then
  if grep -q '^LLM_MODE=' .env; then sed -i.bak 's/^LLM_MODE=.*/LLM_MODE=naive/' .env && rm -f .env.bak
  else echo "LLM_MODE=naive" >> .env; fi
fi
set -a; . ./.env; set +a
MODEL="${LLM_MODEL:-qwen2.5:3b}"
MODE="${LLM_MODE:-openai}"
PORT="${LAB_PORT:-8080}"

mkdir -p logs reports
echo "==> Servisler derleniyor ve başlatılıyor"
docker compose up -d --build

if [ "$MODE" = "naive" ]; then
  echo "==> LLM_MODE=naive: model indirilmeyecek (deterministik simülasyon)."
elif [ "${LLM_BASE_URL:-http://ollama:11434/v1}" = "http://ollama:11434/v1" ]; then
  echo "==> Model indiriliyor: $MODEL (ilk seferde ~2 GB, birkaç dakika sürebilir)"
  for _ in $(seq 1 30); do
    docker compose exec -T ollama ollama list >/dev/null 2>&1 && break
    sleep 2
  done
  docker compose exec -T ollama ollama pull "$MODEL"
else
  echo "==> Harici model API'si kullanılıyor: ${LLM_BASE_URL} (${MODEL})"
fi

echo "==> Sağlık kontrolü"
for _ in $(seq 1 30); do
  if curl -fsS "http://localhost:${PORT}/health" >/dev/null 2>&1; then
    curl -fsS "http://localhost:${PORT}/health"; echo; echo
    echo "Hazır."
    echo "  Portal:            http://localhost:${PORT}"
    LU=$(sed -n 's/^LAB_USER=//p' .env 2>/dev/null); LP=$(sed -n 's/^LAB_PASSWORD=//p' .env 2>/dev/null)
    if grep -q '^LAB_PASSWORD=$' .env 2>/dev/null; then echo "  Giriş:             kapalı"
    else echo "  Giriş:             ${LU:-ogrenci} / ${LP:-aisec2026}"; fi
    echo "  Saldırgan logu:    http://localhost:9999/_log"
    echo "  Terminal:          docker compose exec labs bash"
    exit 0
  fi
  sleep 2
done
echo "Portal yanıt vermedi. Loglar: docker compose logs labs"
exit 1
