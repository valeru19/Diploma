# Слой `api`

HTTP-вход: роутеры, DTO, зависимости авторизации, rate limit.

## Структура

| Каталог | Роль |
|---------|------|
| `dto/` | Pydantic запрос/ответ |
| `dependencies/` | `get_current_user`, HTTPBearer |
| `routers/` | Эндпоинты + `dependencies.py` (`AUTH_REQUIRED`) |
| `services/` | Бизнес-логика |
| `rate_limiter.py` | SlowAPI (Redis) |

## Жизненный цикл запроса

1. `main.py`: для защищённых роутеров — `AUTH_REQUIRED` → `get_current_user`.
2. Роутер валидирует DTO, вызывает сервис (Dishka `FromDishka`).
3. Ответ — DTO; ошибки сервиса → HTTPException.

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
