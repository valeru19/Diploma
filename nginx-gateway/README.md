# Nginx gateway

Отдельный контейнер nginx в роли балансировщика:

- `/api/*` -> `bot-app:8000`
- остальное -> `frontend:4173`

Сертификаты для HTTPS в контейнере (опционально) кладутся в `ssl/`:

- `fullchain.pem`
- `privkey.pem`
