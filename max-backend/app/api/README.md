# Слой `api`

HTTP-вход: роутеры, DTO, зависимости авторизации, rate limit.

## Структура

| Каталог | Роль |
|---------|------|
| `dto/` | Pydantic запрос/ответ |
| `dependencies/` | `get_current_user`, HTTPBearer |
| `exception_handlers.py` | NotFound, Validation, auth/media/message → HTTP |
| `routers/` | Эндпоинты; `registry.py` — агрегатор маршрутов |
| `services/` | Бизнес-логика |
| `rate_limiter.py` | SlowAPI (Redis) |

## Жизненный цикл запроса

1. `registry.py`: `protected_router` с `AUTH_REQUIRED` → `get_current_user`.
2. Роутер валидирует DTO, вызывает сервис (Dishka `FromDishka`).
3. Ответ — DTO; ошибки сервиса → доменные исключения → `exception_handlers.py` (не `HTTPException` в роутерах).

## Авторизация

- **Публично:** `/auth/max/init`, `/password`, `/token`, `/health*`, опционально `session-probe`.
- **Защищено:** остальное — JWT в **cookie** (приоритет) или **Bearer**.
- **Swagger:** `POST /auth/max/token` → Authorize → любой защищённый метод.

Детали и сверка с эталоном: [`docs/AUTH_REQUIREMENTS.md`](../../docs/AUTH_REQUIREMENTS.md).

## Домены API

- **Auth** — MAX initData, пароль, cookie, Bearer, `/me`, logout.
- **Media** — upload → `media_asset_id`.
- **Message** — CRUD каталога контента.
- **Chat** — каталог + sync с MAX.
- **Delivery** — очередь отправки.
- **Broadcast** — ручная стартовая рассылка.

## Rate limiting

- SlowAPI по IP (`rate_limiter.py`).
- Пароль: `AUTH_PASSWORD_IP_RATE_LIMIT` + `PasswordAttemptGuard` в `AuthService`.

## Сквозной сценарий

1. `POST /media/upload` → `media_asset_id`
2. `POST /messages` → `message_primary_key`
3. `POST /deliveries/send-now` → id в очереди
4. `GET /deliveries/{id}` → статус

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../../документация/ПРАВИЛА_КОДА.md).

- Роутеры — только HTTP + DTO + вызов сервиса (`FromDishka`); без `try/except` для доменных ошибок.
- Ошибки — в `exception_handlers.py`; сервисы бросают исключения из `app/core/exceptions.py` и auth/media.
- Auth: `dependencies/auth.py` + `routers/dependencies.py` + сборка в `routers/registry.py`.
- Rate limit — SlowAPI в роутере, guard пароля — в `AuthService`.
- Docstring на каждом handler; импорты только в начале файла.
