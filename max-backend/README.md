# MAX Broadcast Bot

API-управляемый бот для MAX Messenger с поддержкой:
- немедленной отправки сообщений;
- отложенной отправки по времени;
- очереди доставки и фонового worker-процесса.

## Что реализовано

- `FastAPI` + `Dishka` для Web API и dependency injection.
- `PostgreSQL` + `SQLAlchemy` для хранения сущностей и состояния доставки.
- `Alembic` для версионируемых миграций схемы БД.
- `Redis` + `Celery` (`worker` + `beat`) для фоновой обработки очереди.
- `slowapi` (Fixed Window) для защиты API-эндпоинтов от перегрузки по IP.
- **JWT (PyJWT, HS256)**: claims `sub`, `max_user_id`, `iat`, `nbf`, `exp`, `iss`, `aud`, `jti`; leeway для рассинхрона часов; отзыв токенов через Redis denylist (`jti`).
- **Защита `/auth/max/password`**: лимит по `max_user_id` (backoff + lockout в Redis) и отдельный IP-лимит SlowAPI.
- авторизация mini app: проверка подписи MAX `initData`, одноразовый пароль деканата (SHA-256 в конфиге).
- опциональный `long polling` раннер для входящих событий MAX.

## Доменные сущности

- `User` — инициатор задач рассылки.
- `Chat` — беседа MAX (`max_chat_id`).
- `Message` — текст и опционально несколько вложений (`media_asset_ids` / `message_media_links`; загрузка через `POST /media/upload`).
- `MediaAsset` — метаданные файла в `storage/uploads/`.
- `DeliveryQueue` — задача доставки в конкретную беседу:
  - `scheduled_at`, `delivered_at`,
  - `status` (`pending/queued/processing/sent/failed/cancelled`),
  - `attempts`, `last_error`.
- `BroadcastLog` — журнал попыток отправки.

## API

**Авторизация** (публичные, без Bearer на уровне роутера)

- `POST /auth/max/init` — проверка подписи `initData` MAX Web App; при первом входе — `password_required: true`, иначе JWT.
- `POST /auth/max/password` — подтверждение пароля деканата и выдача JWT; многоуровневая защита от перебора (см. ниже).
- `POST /auth/max/logout` — отзыв текущего access-токена (`jti` → Redis denylist до `exp`); Bearer опционален.

Защищённые маршруты: JWT в **HttpOnly cookie** (`AUTH_COOKIE_NAME`) или заголовок `Authorization: Bearer`. После decode PyJWT проверяется denylist `jti` в Redis. Настройки cookie: `AUTH_COOKIE_*` в `.env.example`.

**Медиа**

- `POST /media/upload` — загрузка файла (MIME/magic bytes/лимит размера) → `media_asset_id` для `Message.media_asset_ids[]`.
- Worker: [`app/bot/media_delivery.py`](app/bot/media_delivery.py) — группировка вложений под лимиты MAX (см. [`документация/МЕДИА_И_STORAGE.md`](../документация/МЕДИА_И_STORAGE.md)).

**Сообщения и беседы (CRUD)**

- `GET|POST /messages`, `GET|PATCH|DELETE /messages/{id}` — каталог рассылок (текст и/или `media_asset_ids[]`).
- `GET|POST /chats`, `GET|PATCH|DELETE /chats/{id}` — локальный каталог бесед (`max_chat_id`, `title`, `is_active`).

**Очередь доставки**

- `POST /deliveries/send-now` — постановка в очередь «сейчас»; в теле `chat_ids` — **внешние** `max_chat_id` MAX.
- `POST /deliveries/schedule` — отложенная отправка (`scheduled_at` обязателен и в будущем).
- `POST /deliveries/{queue_item_primary_key}/cancel` — отмена задачи.
- `GET /deliveries/{queue_item_primary_key}` — статус задачи.
- `GET /deliveries?skip=&limit=` — страница очереди: ответ `{ "items": [...], "total": N }`, `limit` по умолчанию до 100.

**Прочее**

- `POST /broadcast/startup` — ручной запуск стартовой рассылки по чатам из MAX API.
- `GET /health` — liveness (процесс жив).
- `GET /health/ready` — readiness (PostgreSQL + Redis); при сбое — HTTP 503.

Все API-эндпоинты, кроме `/auth/max/*` и `/health`, требуют `Authorization: Bearer <access_token>`.

## Очередь и воркер

Очередь доставки хранится в PostgreSQL (`delivery_queues`) — **реляционная очередь**; Celery только исполняет уже захваченные задачи.

- `Celery Beat` периодически запускает `dispatch_due_delivery_queue_items`.
- Диспетчер **атомарно** забирает due-записи: `FOR UPDATE SKIP LOCKED`, `pending` → `queued`, затем `commit` (см. `DeliveryQueueRepository.claim_due_pending_for_dispatch`).
- После commit для каждого захваченного `primary_key` ставится `send_delivery_queue_item`.
- Worker отправляет в MAX API (текст + медиа) и обновляет статус (`sent` / `failed` / `retrying` при временных ошибках).
- Retry: exponential backoff + `attachment.not.ready` (см. [`документация/RETRY_ОЧЕРЕДИ_ДОСТАВКИ.md`](../документация/RETRY_ОЧЕРЕДИ_ДОСТАВКИ.md)).

При нескольких инстансах Beat параллельные диспетчеры **не дублируют** одни и те же ID: занятые строки пропускаются (`SKIP LOCKED`), уже переведённые в `queued` не попадают в выборку `pending`.

Подробно: [`документация/ОЧЕРЕДЬ_ДОСТАВКИ_FOR_UPDATE_SKIP_LOCKED.md`](../документация/ОЧЕРЕДЬ_ДОСТАВКИ_FOR_UPDATE_SKIP_LOCKED.md).

Файлы:

- `app/repositories/delivery_queue_repository.py` — захват очереди
- `app/worker/celery_app.py`, `app/worker/tasks.py`

## Безопасность и лимиты

### JWT (`app/core/jwt_token_service.py`)

- Выпуск и проверка через **PyJWT** (не самописная криптография).
- Проверяются `exp`, `iat`, `nbf`, `iss`, `aud`, подпись; `JWT_LEEWAY_SECONDS` допускает небольшой рассинхрон часов («токен из будущего» без leeway отклоняется).
- Каждый токен содержит уникальный `jti` (UUID).

### Отзыв токенов (`app/core/token_revocation_store.py`)

- При logout: `jti` записывается в Redis (`jwt:revoked:{jti}`) с TTL = оставшееся время жизни токена.
- `get_current_user` → `AuthService.get_current_user` (Redis fast path, denylist `jti`, `set_current_user_id`).
- `POST /auth/max/token` — login для Swagger (Bearer); mini app — HttpOnly cookie.
- Сверка требований: [`docs/AUTH_REQUIREMENTS.md`](docs/AUTH_REQUIREMENTS.md).

### Brute-force на пароль (`app/core/password_attempt_guard.py`)

Идентификатор цели — SHA-256 от `max_user_id` (после валидации initData). Статус пользователя в БД **не** меняется (нет DoS-блокировки аккаунта).

| Механизм | Переменные |
|----------|------------|
| Счётчик ошибок в окне | `AUTH_PASSWORD_FAILURE_WINDOW_SECONDS` |
| Экспоненциальная задержка между попытками | `AUTH_PASSWORD_BACKOFF_SECONDS` (например `1,5,30,300`) |
| Lockout после N ошибок | `AUTH_PASSWORD_MAX_ATTEMPTS`, `AUTH_PASSWORD_LOCKOUT_SECONDS` |
| Лимит по IP (SlowAPI) | `AUTH_PASSWORD_IP_RATE_LIMIT` |

При блокировке: HTTP **429** и заголовок `Retry-After`. При успешном входе счётчики в Redis сбрасываются.

### Rate Limit API (SlowAPI)

Стратегия `Fixed Window`, storage — Redis. Ключ по IP (`get_remote_address`).

- `API_RATE_LIMIT_READ` (по умолчанию `120/minute`) — GET.
- `API_RATE_LIMIT_WRITE` (по умолчанию `30/minute`) — POST/PATCH/DELETE.
- Дополнительно на `POST /auth/max/password` — `AUTH_PASSWORD_IP_RATE_LIMIT`.

## Long Polling

Long polling подключается флагом:
- `MAX_LONG_POLLING_ENABLED=true`

Реализация:
- `app/bot/long_polling.py`

## Конфигурация

Все переменные с пояснениями и примерами значений — в `.env.example`.

Группы:

- **MAX** — `MAX_TOKEN`, `MAX_API_BASE_URL`, `MAX_REQUEST_TIMEOUT`, `MAX_BROADCAST_RPS`, `MAX_LONG_POLLING_ENABLED`
- **API / Celery** — `API_RATE_LIMIT_*`, `CELERY_*`, `STARTUP_BROADCAST_TEXT`, `CORS_ALLOW_ORIGINS`
- **Инфраструктура** — `REDIS_URL`, `DATABASE_URL`, `LOG_LEVEL`
- **Авторизация** — `AUTH_MAX_INIT_DATA_TTL_SECONDS`, `DEAN_ACCESS_PASSWORD_SHA256`
- **JWT** — `JWT_SECRET`, `JWT_ACCESS_TOKEN_TTL_MINUTES`, `JWT_ISSUER`, `JWT_AUDIENCE`, `JWT_LEEWAY_SECONDS`
- **Пароль деканата (Redis)** — `AUTH_PASSWORD_*`
- **Cookie** — `AUTH_COOKIE_NAME`, `AUTH_COOKIE_SECURE`, `AUTH_COOKIE_SAMESITE`, `AUTH_COOKIE_PATH`
- **Медиа / доставка** — `MEDIA_*_MAX_BYTES`, `DELIVERY_ATTACHMENT_*`, `DELIVERY_MAX_RETRIES`, `MEDIA_MAX_ATTACHMENT_TOKEN_CACHE_TTL`

## Фронтенд (мини-приложение)

Клиент мини-приложения вынесен в отдельный проект `max-frontend` (Vite + React + TypeScript). По умолчанию dev-сервер фронта поднимается на `http://localhost:5173` и обращается к этому backend по `http://localhost:8000`. Не забудьте в `.env` бэкенда указать URL фронта в `CORS_ALLOW_ORIGINS`.

## Миграции БД

Источник схемы: ORM-модели в `app/models/*`.

Перед первым запуском приложения примените миграции:

```powershell
poetry run alembic upgrade head
```

Создание новой миграции после изменения моделей:

```powershell
poetry run alembic revision --autogenerate -m "describe_change"
```

Рекомендуемый цикл изменений схемы:

1. Изменить ORM-модели в `app/models/*`.
2. Сгенерировать миграцию через `--autogenerate`.
3. Проверить и при необходимости поправить файл в `alembic/versions/*`.
4. Применить: `poetry run alembic upgrade head`.

## Запуск

1. Скопируйте `.env.example` в `.env` и заполните переменные.
2. Установите зависимости:

```powershell
poetry install
```

3. Поднимите контейнеры:

```powershell
docker compose up --build
```

Публикация Redis на хосте: `6379:6379`. Если порт 6379 уже занят (локальный Redis), остановите конфликтующий процесс либо временно измените левую часть маппинга в `docker-compose.yml` (внутри compose-сети URL `redis://redis:6379` не меняется).

Сервисы:
- `bot-app` — FastAPI API;
- `bot-worker` — Celery worker;
- `bot-beat` — Celery beat;
- `redis`, `postgres`.

## Продакшен (краткий чеклист)

- `alembic upgrade head` после деплоя (в compose — сервис `migrate`).
- Мониторинг: `GET /health/ready` (БД + Redis); в Docker — healthcheck `bot-app` в `docker-compose.yml`.
- `AUTH_COOKIE_SECURE=true`, HTTPS, `JWT_SECRET` и `DEAN_ACCESS_PASSWORD_SHA256` только из секретов (не из git).
- `CORS_ALLOW_ORIGINS` — только домены mini app (через запятую).
- `STARTUP_BROADCAST_ENABLED=false` — не слать сообщение во все чаты при каждом рестарте.
- `AUTH_SESSION_PROBE_ENABLED=false` — отключить диагностический `/auth/max/session-probe`.
- Volume `storage/uploads` смонтирован и доступен worker и API.
- Не публиковать порты `5432`/`6379` наружу; сменить пароль PostgreSQL в prod.
- Сверка замечаний ревью: [`документация/СВЕРКА_ЗАМЕЧАНИЙ_РЕВЬЮ.md`](../документация/СВЕРКА_ЗАМЕЧАНИЙ_РЕВЬЮ.md).

## Тесты

```powershell
poetry run pytest -q
```

Каталог `tests/` (единственный `testpaths` в `pytest.ini`):

| Файл | Назначение |
|------|------------|
| `test_jwt_token_service.py` | PyJWT: claims, leeway, tampered `aud` |
| `test_password_attempt_guard.py` | lockout, backoff, сброс при успехе |
| `test_delivery_queue_claim.py` | `FOR UPDATE SKIP LOCKED` |
| `test_delivery_service.py`, `test_delivery_router_openapi.py` | доставка и OpenAPI |
| `test_media_validation.py` | лимиты и magic bytes |
| `test_startup_broadcast.py` | стартовая рассылка |
| `test_auth_user_cache_rebuild.py` | Redis fast path, detached User |

На Windows с **pyenv-win** нужна выбранная версия Python (в репозитории есть `.python-version` для Poetry), иначе `poetry run` может падать на shim `python.BAT`.

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../документация/ПРАВИЛА_КОДА.md). По слоям — `app/**/README.md`.

- Слои: router → service → repository; исключения в `app/api/exception_handlers.py`.
- Auth: `docs/AUTH_REQUIREMENTS.md`; Redis с AOF для denylist/Celery/cache.
- Перед push: `poetry run pytest -q`; публикация в GitLab `max-backend`, не корень монорепо.
