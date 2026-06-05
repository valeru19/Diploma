#!/usr/bin/env bash
# Обновление и пересборка на сервере (/opt/max-broadcast).
# Использование: bash scripts/deploy-prod.sh [/opt/max-broadcast]
set -euo pipefail

ROOT="${1:-/opt/max-broadcast}"
cd "$ROOT"

if [ -d .git ]; then
  echo "==> git pull"
  git pull --ff-only
else
  echo "WARN: нет .git — обновите файлы вручную (rsync / cat) и запустите снова"
fi

ENV_FILE="${ROOT}/max-backend/.env"
if [ -f "$ENV_FILE" ]; then
  echo "==> проверка $ENV_FILE (CORS / cookies)"
  grep -q '^CORS_ALLOW_ORIGINS=' "$ENV_FILE" || echo 'CORS_ALLOW_ORIGINS=https://maxbotpnipu.ru' >>"$ENV_FILE"
  grep -q '^AUTH_COOKIE_SECURE=' "$ENV_FILE" || echo 'AUTH_COOKIE_SECURE=true' >>"$ENV_FILE"
  grep -q '^AUTH_COOKIE_SAMESITE=' "$ENV_FILE" || echo 'AUTH_COOKIE_SAMESITE=none' >>"$ENV_FILE"
  grep -q '^AUTH_COOKIE_PATH=' "$ENV_FILE" || echo 'AUTH_COOKIE_PATH=/api' >>"$ENV_FILE"
else
  echo "WARN: нет $ENV_FILE"
fi

echo "==> docker compose up -d --build"
docker compose up -d --build bot-app bot-worker bot-beat frontend gateway migrate

echo "==> network_mode bot-app"
docker inspect max-bot-app --format '{{.HostConfig.NetworkMode}}' || true

echo "==> MAX API из контейнера"
docker exec max-bot-app python -c "
import httpx, os
r = httpx.get(
    'https://platform-api.max.ru/chats',
    headers={'Authorization': os.environ['MAX_TOKEN']},
    timeout=15,
)
print(r.status_code, r.text[:120])
" || echo "WARN: проверка MAX API не прошла"

echo "==> health (gateway HTTPS :8443 — на :8080 будет 301)"
curl -kfsS "https://127.0.0.1:8443/api/health/ready" && echo ""
curl -kfsS -o /dev/null "https://127.0.0.1:8443/miniapp/" && echo "OK miniapp"

echo "Готово. Проверьте https://maxbotpnipu.ru/miniapp/ и команду /start у бота."
