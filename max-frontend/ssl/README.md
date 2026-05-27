# TLS-сертификаты для контейнера frontend

Положите в эту папку (на сервере **не коммитьте** приватный ключ):

| Файл | Описание |
|------|----------|
| `fullchain.pem` | Сертификат + цепочка (Let's Encrypt: `fullchain.pem`) |
| `privkey.pem` | Приватный ключ |

Пример с certbot на хосте:

```bash
sudo cp /etc/letsencrypt/live/maxbotpnipu.ru/fullchain.pem /opt/max-broadcast/max-frontend/ssl/
sudo cp /etc/letsencrypt/live/maxbotpnipu.ru/privkey.pem /opt/max-broadcast/max-frontend/ssl/
sudo chmod 644 /opt/max-broadcast/max-frontend/ssl/fullchain.pem
sudo chmod 600 /opt/max-broadcast/max-frontend/ssl/privkey.pem
```

После копирования пересоберите и перезапустите frontend:

```bash
docker compose build frontend
docker compose up -d --force-recreate frontend
```

Если файлов нет, контейнер стартует **только на HTTP :80** (для локальной разработки).

## URL mini app в MAX

В кабинете бота укажите:

```text
https://maxbotpnipu.ru/miniapp/
```

Попросите ИТ открыть в WAF (снаружи) пути:

- `/miniapp/` и `/miniapp/*`
- `/api/*`
