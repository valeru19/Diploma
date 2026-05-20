# DTO-контракты

## Назначение
DTO (Data Transfer Object) описывают транспортный контракт API:
- какие поля принимает ручка;
- какие поля возвращаются клиенту;
- какие поля обязательные, а какие опциональные.

DTO не являются ORM-моделями БД и нужны именно для безопасной передачи данных между слоями.

## Файлы и объекты

### `broadcast.py`
- **`BroadcastResultDTO`**
  - `sent` — сколько попыток отправки успешны.
  - `failed` — сколько попыток завершились ошибкой.
  - Используется в startup/manual broadcast.

### `message.py`
- **`MessageCreateRequestDTO`**
  - Вход для `POST /messages`.
  - `author_primary_key` (опционально), `text`.
- **`MessageUpdateRequestDTO`**
  - Вход для `PATCH /messages/{id}`.
  - Частичное обновление (`exclude_unset` в сервисе).
- **`MessageDTO`**
  - Ответ API по Message.
  - `primary_key`, `author_primary_key`, `text`.

### `chat.py`
- **`ChatCreateRequestDTO`**
  - Вход для `POST /chats`.
  - Ключевое поле: `max_chat_id` (внешний ID MAX).
- **`ChatUpdateRequestDTO`**
  - Вход для `PATCH /chats/{id}`.
  - Обновляет `title`, `is_active`.
- **`ChatDTO`**
  - Ответ API по Chat.
  - Содержит внутренний `primary_key` и внешний `max_chat_id`.

### `delivery.py`
- **`DeliveryCreateRequestDTO`**
  - Вход для `POST /deliveries/send-now` и `POST /deliveries/schedule`.
  - `message_primary_key`, `chat_ids`, `source`, `scheduled_at`.
- **`DeliveryCreateResultDTO`**
  - Результат постановки в очередь.
  - Список созданных/найденных `queue_item_primary_keys`, `created_count`.
- **`DeliveryQueueItemDTO`**
  - Расширенный статус одной записи очереди.
  - Включает и внутренние ID, и `max_chat_id`, и технические поля (`attempts`, `last_error`).

## Пример передачи данных
1. Клиент отправляет `DeliveryCreateRequestDTO`.
2. Сервис создает `DeliveryQueue` ORM-строки.
3. Сервис возвращает `DeliveryCreateResultDTO`.
4. Роутер отдает его клиенту как JSON.

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../../../документация/ПРАВИЛА_КОДА.md).

- DTO — только транспорт; без ORM и без вызовов БД.
- Поля и ограничения синхронизировать с фронтом (`lib/validation.ts`, `mediaLimits.ts`).
- Новые поля — обновить этот README и при необходимости OpenAPI-примеры.
