# Слой `app`: общая карта

## Что это за слой
`app` — это основной runtime приложения.  
Здесь находятся все рабочие части сервиса: HTTP API, бизнес-логика, работа с БД, интеграция с MAX API и фоновые задачи Celery.

## Как устроен слой
- `api` — HTTP-контракты, роутеры и сервисы use-case.
- `bot` — клиент внешнего MAX API и long polling.
- `core` — конфиг, DI-контейнер, сессии БД, базовые исключения.
- `models` — ORM-сущности домена.
- `repositories` — доступ к данным через ORM.
- `utils` — общие утилиты (логирование, limiter).
- `worker` — обработка очереди отправки в фоне.

## Сквозной поток данных (пример)
Пример: “отправить сообщение через 1 час в два чата”.
1. Клиент вызывает `POST /messages` -> создается `Message`.
2. Клиент вызывает `POST /deliveries/schedule` с `message_primary_key` и `chat_ids`.
3. `DeliveryService` проверяет `Message`, нормализует чаты, создает строки в `DeliveryQueue`.
4. Celery Beat периодически запускает dispatch.
5. Worker берет due-записи из `DeliveryQueue`, отправляет через `MaxApiClient`.
6. Worker обновляет статус очереди и пишет `BroadcastLog`.

## Ключевые объекты домена
- `Message` — “что отправлять” (текст и/или вложения через `message_media_links`).
- `MediaAsset` — файл на диске + метаданные в БД.
- `Chat` — “куда отправлять” (внешний `max_chat_id` + внутренний `primary_key`).
- `DeliveryQueue` — “когда и в каком статусе отправка”.
- `BroadcastLog` — “чем закончилась попытка отправки”.

## Безопасность

- **Вход**: `auth_router` → `AuthService` → MAX `initData` + пароль деканата.
- **Сессия**: JWT в HttpOnly cookie или Bearer; `get_current_user` → Redis fast path → `AuthService`.
- **Пароль**: `PasswordAttemptGuard` (Redis, по `max_user_id`).
- **Защита API**: `AUTH_REQUIRED` в `api/routers/registry.py` на messages/chats/deliveries/media/broadcast.
- **Swagger login**: `POST /auth/max/token`. Сверка: `docs/AUTH_REQUIREMENTS.md`.

## Важные замечания

- Ограничение входящего API-трафика: `slowapi` + Redis (по IP).
- Фоновая обработка: Celery worker + beat.
- Схема БД: Alembic + при необходимости dev-совместимость в `main.py`.

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../документация/ПРАВИЛА_КОДА.md).

- Не смешивать слои: `api` не ходит в ORM напрямую; `worker`/`bot` — через сервисы/репозитории.
- Точка входа HTTP — `main.py` → `api_router` из `registry.py` только.
- Новые доменные сущности — модель + репозиторий + сервис + DTO + роутер + README слоя.
