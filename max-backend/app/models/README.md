# ORM-модели (`models`)

## Назначение
`models` описывает структуру данных в PostgreSQL: таблицы, поля, связи и ограничения.

## Сущности

### `User`
- Кто инициирует создание сообщений.
- Ключевые поля: `max_user_id`, `username`, `display_name`.
- Связь: `User -> Message` (один ко многим).

### `Message`
- Что отправлять (контент).
- Поля: `author_primary_key`, `text`; вложения — `message_media_links` → `MediaAsset` (legacy: `media_asset_id`).
- Связь: `Message -> DeliveryQueue` (одно сообщение может быть запланировано в много чатов).

### `MediaAsset`
- Файл на диске (`file_path`, `mime_type`, `size_bytes`) и метаданные для MAX upload.

### `MessageMediaLink`
- Связь N вложений с сообщением (`sort_order`).

### `Chat`
- Куда отправлять.
- Поля:
  - `primary_key` — внутренний ID в БД;
  - `max_chat_id` — внешний ID MAX API;
  - `is_active` — можно ли отправлять в чат.

### `DeliveryQueue`
- Очередь плановой/немедленной доставки (реляционная очередь в PostgreSQL).
- Ключевые поля: `message_primary_key`, `chat_primary_key`, `scheduled_at`, `status`, `attempts`.
- Диспетчер worker: `FOR UPDATE SKIP LOCKED`, переход `pending` → `queued` в одной транзакции.
- Ограничение уникальности: `(message_primary_key, chat_primary_key)`.
- Это гарантирует, что одна и та же Message не дублится в один и тот же чат.

### `BroadcastLog`
- Журнал попыток отправки.
- Содержит ссылку на сообщение, целевой чат, источник, результат (`sent/failed`).

## Пример бизнес-связи
`Message(10)` + `Chat(5)` -> `DeliveryQueue(42)` -> worker отправляет -> `BroadcastLog` фиксирует результат.

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../../документация/ПРАВИЛА_КОДА.md).

- ORM-модели без HTTP и без валидации API; миграции Alembic при смене схемы.
- Связи и ограничения уникальности документировать в этом README.
