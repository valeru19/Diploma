# Роутеры (HTTP-слой)

## Назначение
Роутер — это контроллер API. Он:
- принимает HTTP-запрос;
- валидирует данные через DTO;
- вызывает сервис;
- переводит сервисные ошибки в HTTP-коды.

## Карта безопасности

В `app/main.py`:

- `auth_router` — **без** глобального `require_access_token`; выставляет HttpOnly cookie с JWT.
- `media_router`, `broadcast_router`, `delivery_router`, `chat_router`, `message_router` — cookie или Bearer + `require_access_token`.

### Публичные

- `GET /health` — liveness
- `GET /health/ready` — readiness (PostgreSQL + Redis; 503 при сбое)
- `POST /auth/max/init`, `POST /auth/max/password` (+ SlowAPI + guard)
- `POST /auth/max/logout` — отзыв `jti` + очистка cookie
- `GET /auth/max/session-probe` — только при `AUTH_SESSION_PROBE_ENABLED=true` (отладка)

### Защищённые (HttpOnly cookie или Bearer + denylist `jti`)

- `GET /auth/max/me` — текущая сессия
- `messages`, `chats`, `deliveries`, `media`, `broadcast`

## Роутеры и ручки

### `auth_router.py`
- `POST /auth/max/init` — вход по `initData`; cookie при уже подтверждённом пароле.
- `POST /auth/max/password` — пароль деканата → Set-Cookie; при блокировке **429** + `Retry-After`.
- `GET /auth/max/me` — сессия по cookie.
- `POST /auth/max/logout` — denylist + Clear-Cookie (204).

### `broadcast_router.py`
- `POST /broadcast/startup`
  - Ручной запуск стартовой рассылки.
  - Возвращает агрегат: `sent/failed`.

### `media_router.py`
- `POST /media/upload` — файл → `MediaAssetDTO` (`primary_key` для Message).

### `message_router.py`
- `POST /messages` — создать Message (текст и/или `media_asset_ids[]`).
- `GET /messages` — список Message.
- `GET /messages/{id}` — получить одну Message.
- `PATCH /messages/{id}` — обновить текст Message.
- `DELETE /messages/{id}` — удалить Message (если не используется в очереди).

### `chat_router.py`
- `POST /chats` — создать локальный Chat.
- `GET /chats` — список Chat.
- `GET /chats/{id}` — получить Chat.
- `PATCH /chats/{id}` — обновить `title/is_active`.
- `DELETE /chats/{id}` — удалить Chat.

### `delivery_router.py`
- `POST /deliveries/send-now` — поставить Message в очередь немедленно.
- `POST /deliveries/schedule` — поставить Message в очередь на будущее время (`scheduled_at` обязателен и в будущем; ошибки валидации — 422).
- `POST /deliveries/{id}/cancel` — отменить элемент очереди.
- `GET /deliveries/{id}` — статус одного элемента очереди.
- `GET /deliveries` — постраничный список (`skip`, `limit`, `scope=queue|history`; ответ: `items` + `total`).

## Пример сквозного сценария
1. `POST /messages` -> получаем `message_primary_key`.
2. `POST /deliveries/schedule` с `chat_ids` -> создаются queue-записи.
3. `GET /deliveries/{id}` -> видим переходы статуса.

## Обмен с другими слоями
- Вход: HTTP JSON -> DTO.
- Выход: DTO -> HTTP JSON.
- Логика: только в сервисах, не в роутерах.
