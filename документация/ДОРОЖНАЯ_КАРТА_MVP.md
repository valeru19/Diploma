# Дорожная карта разработки MVP

Документ отражает состояние монорепозитория **`max-backend/`** + **`max-frontend/`** + **`документация/`**. Устаревший каталог `max-bot/` не используется.

## Реализовано

- **MVP-00** ✅ — Python-каркас, Docker, `docker-compose`.
- **MVP-01** ✅ — FastAPI, `/health`.
- **MVP-02** ✅ — Dishka DI.
- **MVP-03** ✅ — стартовая рассылка через MAX API.
- **MVP-04** ✅ — `BroadcastLog`, PostgreSQL.
- **MVP-05** ✅ — structlog, `SimpleRateLimiter`, тесты стартовой рассылки.
- **MVP-06** ✅ — Poetry.
- **MVP-07** ✅ — слои `core` / `api` / `models` / `repositories`.
- **MVP-08** ✅ — Alembic (`alembic/versions/`), миграции вместо единственного runtime-DDL (в `main.py` может оставаться dev-совместимость).
- **MVP-09** ✅ — доменная модель очереди: `Message`, `Chat`, `DeliveryQueue`, CRUD API.
- **MVP-10** ✅ — Celery + Redis worker/beat.
- **MVP-11** ✅ — SlowAPI (read/write лимиты по IP).
- **MVP-12** ✅ — авторизация mini app: `initData`, пароль деканата, пользователь в БД.
- **MVP-13** ✅ — фронтенд mini app (`max-frontend`): сообщения, беседы, очередь доставки.
- **MVP-14** ✅ — JWT (PyJWT): `iss`/`aud`/`iat`/`nbf`/`exp`/`jti`, leeway, denylist в Redis, `POST /auth/max/logout`.
- **MVP-15** ✅ — защита `POST /auth/max/password`: `PasswordAttemptGuard` (backoff + lockout по `max_user_id`) + IP-лимит SlowAPI.

## Следующие этапы

- **MVP-16** ⏳ — HttpOnly cookies, отказ от хранения JWT в `localStorage`; logout на фронте.
- **MVP-17** ✅ — атомарный dispatch очереди (`FOR UPDATE SKIP LOCKED`, `claim_due_pending_for_dispatch`).
- **MVP-17b** ✅ — retry/backoff + jitter в Celery; статус `retrying`; reaper для зависших `queued` — ⏳.
- **MVP-18** ✅ — медиа: `MediaAsset`, `POST /media/upload`, local storage, MAX multipart, `Message.media_asset_id`.
- **MVP-19** ⏳ — расширение тестов API/auth и E2E сценариев mini app.
- **MVP-20** ⏳ — синхронизация PlantUML C4-диаграмм с именами `max-backend` и компонентами security.

## Контрольные точки

- **A** — стабильный Docker-старт, `/health` OK.
- **B** — очередь доставки: постановка через API → отправка worker → статусы в БД.
- **C** — безопасный вход: валидный JWT, отзыв при logout, блокировка перебора пароля.
- **D** — mini app: полный цикл «сообщение → беседы → отправка / расписание» без обхода авторизации.
