#!/usr/bin/env bash
# Полный перезапуск стека на сервере (из /opt/max-broadcast).
set -euo pipefail

ROOT="${1:-/opt/max-broadcast}"
cd "$ROOT"

echo "==> docker compose down"
docker compose down --remove-orphans

echo "==> rebuild frontend + gateway"
docker compose build --no-cache frontend gateway

echo "==> docker compose up"
docker compose up -d

echo "==> wait for health"
for i in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:8080/api/health/ready" >/dev/null 2>&1 \
    && curl -fsS "http://127.0.0.1:8080/miniapp/" >/dev/null 2>&1; then
    echo "OK: gateway HTTP checks passed"
    break
  fi
  if [ "$i" -eq 60 ]; then
    echo "WARN: health checks did not pass in time"
    docker compose ps
    docker compose logs --tail=40 gateway frontend bot-app
    exit 1
  fi
  sleep 2
done

if command -v systemctl >/dev/null 2>&1; then
  echo "==> reload host nginx (if installed)"
  sudo systemctl reload nginx 2>/dev/null || true
fi

echo "==> HTTPS via gateway :8443"
curl -kfsS "https://127.0.0.1:8443/miniapp/" -o /dev/null && echo "OK: /miniapp/"
curl -kfsS "https://127.0.0.1:8443/api/health/ready" && echo ""

echo "Done. Check https://maxbotpnipu.ru/miniapp/ from browser."
