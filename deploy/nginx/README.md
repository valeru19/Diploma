# Nginx на bot-2

## Сейчас (без SSL)

На сервере из каталога репозитория:

```bash
cd /opt/max-broadcast
sudo cp deploy/nginx/max-broadcast.conf /etc/nginx/sites-available/max-broadcast
sudo ln -sf /etc/nginx/sites-available/max-broadcast /etc/nginx/sites-enabled/max-broadcast
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
```

Проверка:

```bash
curl -sI http://127.0.0.1/ | grep -i content-length    # ~805
curl -s http://127.0.0.1/ | head -3                   # MAX Broadcast
curl -s http://bot-2.dmz.vmmb.pstu.ru/api/health/ready
```

## Позже (HTTPS)

1. Положить сертификат в `/etc/ssl/bot-2/fullchain.pem` и `privkey.pem`.
2. Скопировать `max-broadcast-https.conf.example` → `/etc/nginx/sites-available/max-broadcast`.
3. `sudo nginx -t && sudo systemctl reload nginx`.
4. В `max-backend/.env`: `AUTH_COOKIE_SECURE=true`, `CORS_ALLOW_ORIGINS=https://maxbotpnipu.ru`, затем `docker compose up -d --force-recreate bot-app`.

## Ошибка `cannot load certificate ... fullchain.pem`

В активном конфиге остался блок `listen 443` без файлов. Используйте `max-broadcast.conf` (только порт 80).
