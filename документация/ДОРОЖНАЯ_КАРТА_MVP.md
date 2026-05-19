# Дорожная карта разработки MVP

Документ отражает состояние монорепозитория **`max-backend/`** + **`max-frontend/`** + **`документация/`**. Устаревший каталог `max-bot/` не используется.

На GitLab код публикуется в **три репозитория** (см. корневой `README.md`): `max-backend`, `max-frontend`, `documentation`.

## Реализовано

- **MVP-00** ✅ — Python-каркас, Docker, `docker-compose`.
- **MVP-01** ✅ — FastAPI, `/health`, `/health/ready` (PostgreSQL + Redis).
- **MVP-02** ✅ — Dishka DI.
- **MVP-03** ✅ — стартовая рассылка через MAX API (`STARTUP_BROADCAST_ENABLED` для prod).
- **MVP-04** ✅ — `BroadcastLog`, PostgreSQL.
- **MVP-05** ✅ — structlog, `SimpleRateLimiter`, тесты стартовой рассылки.
- **MVP-06** ✅ — Poetry.
- **MVP-07** ✅ — слои `core` / `api` / `models` / `repositories`.
- **MVP-08** ✅ — Alembic (`alembic/versions/`).
- **MVP-09** ✅ — доменная модель очереди: `Message`, `Chat`, `DeliveryQueue`, CRUD API.
- **MVP-10** ✅ — Celery + Redis worker/beat.
- **MVP-11** ✅ — SlowAPI (read/write лимиты по IP).
- **MVP-12** ✅ — авторизация mini app: `initData`, пароль деканата, пользователь в БД.
- **MVP-13** ✅ — фронтенд mini app (`max-frontend`): сообщения, беседы, очередь и история доставки.
- **MVP-14** ✅ — JWT (PyJWT): `iss`/`aud`/`iat`/`nbf`/`exp`/`jti`, leeway, denylist в Redis, `POST /auth/max/logout`.
- **MVP-15** ✅ — защита `POST /auth/max/password`: `PasswordAttemptGuard` + IP-лимит SlowAPI.
- **MVP-16** ✅ — HttpOnly cookie (`auth_cookies.py`), JWT **не** в `localStorage` на фронте; кнопка «Выйти» + `POST /auth/max/logout`; 401 → сброс сессии.
- **MVP-17** ✅ — атомарный dispatch очереди (`FOR UPDATE SKIP LOCKED`, `claim_due_pending_for_dispatch`).
- **MVP-17b** ✅ — Celery retry/backoff + jitter; статус `retrying`; финальный `failed` после исчерпания попыток.
- **MVP-18** ✅ — медиа: `MediaAsset`, `message_media_links`, `POST /media/upload`, local storage, `media_delivery.py`, несколько вложений в каталоге.

## Следующие этапы

- **MVP-17c** ⏳ — reaper для «зависших» записей `queued`/`processing` (не реализован).
- **MVP-19** ⏳ — расширение интеграционных/E2E тестов (сейчас 21 unit/integration в `max-backend/tests/`, без полного E2E mini app).
- **MVP-20** ⏳ — синхронизация PlantUML C4 с именами `max-backend` / `max-frontend` и блоком security (cookie, denylist).

## Контрольные точки

- **A** — стабильный Docker-старт, `/health` и `/health/ready` OK.
- **B** — очередь доставки: постановка через API → отправка worker → статусы в БД.
- **C** — безопасный вход: HttpOnly cookie, отзыв при logout, блокировка перебора пароля.
- **D** — mini app: полный цикл «сообщение (+ медиа) → беседы → отправка / расписание» без обхода авторизации.
