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

- **Вход**: `auth_router` → `AuthService` → проверка MAX `initData` и пароля деканата.
- **Сессия API**: access JWT в **HttpOnly cookie** (`auth_cookies.py`) или Bearer; проверка через `JwtTokenService`, отзыв по `jti` (`TokenRevocationStore`).
- **Защита пароля**: `PasswordAttemptGuard` (Redis, по `max_user_id`).
- **Запросы к API**: `require_access_token` на роутерах messages/chats/deliveries/media/broadcast.

## Важные замечания

- Ограничение входящего API-трафика: `slowapi` + Redis (по IP).
- Фоновая обработка: Celery worker + beat.
- Схема БД: Alembic + при необходимости dev-совместимость в `main.py`.
