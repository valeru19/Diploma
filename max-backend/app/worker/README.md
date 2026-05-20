# Фоновый слой (`worker`)

## Назначение

`worker` обрабатывает очередь доставки асинхронно, вне HTTP-запросов. Источник истины очереди — таблица PostgreSQL `delivery_queues` (реляционная очередь), а Celery/Redis — транспорт на исполнение.

Подробное описание защиты от гонки диспетчера: [`документация/ОЧЕРЕДЬ_ДОСТАВКИ_FOR_UPDATE_SKIP_LOCKED.md`](../../../документация/ОЧЕРЕДЬ_ДОСТАВКИ_FOR_UPDATE_SKIP_LOCKED.md).

## Файлы и роли

### `celery_app.py`

- Конфигурирует Celery-приложение.
- Настраивает периодический запуск dispatch-задачи через beat (`CELERY_QUEUE_POLL_INTERVAL_SEC`).

### `tasks.py`

#### `dispatch_due_delivery_queue_items` (диспетчер)

1. В **одной транзакции** вызывает `DeliveryQueueRepository.claim_due_pending_for_dispatch`:
   - `SELECT … FOR UPDATE SKIP LOCKED` по `pending` и `scheduled_at <= now`;
   - сразу `status = 'queued'` для захваченных строк.
2. **`COMMIT`** — другие инстансы Beat не увидят эти строки как `pending`.
3. После commit — `send_delivery_queue_item.delay(primary_key)` только для захваченных ID.

Так исключается двойная постановка одной и той же доставки при нескольких `bot-beat` или параллельных вызовах диспетчера.

#### `send_delivery_queue_item` (исполнитель)

1. Загружает запись с `chat` / `message`.
2. Работает только если `status == 'queued'` (иначе warning и выход).
3. `queued` → `processing` → отправка в MAX API (через `media_delivery`) → `sent` / `failed` / `retrying`.
4. При временной ошибке (сеть, 5xx, `attachment.not.ready`) — `retrying` + Celery retry с backoff.
5. Пишет `BroadcastLog`.

Подробно: [`документация/RETRY_ОЧЕРЕДИ_ДОСТАВКИ.md`](../../../документация/RETRY_ОЧЕРЕДИ_ДОСТАВКИ.md).

## Состояния очереди

```text
pending → queued → processing → sent | failed
                ↘ retrying → (повтор Celery) → sent | failed
                ↘ cancelled (из API, терминально)
```

## Пример

Запись `DeliveryQueue(primary_key=15)` с `scheduled_at` в прошлом:

1. Beat → диспетчер захватывает строку (`SKIP LOCKED`) → `queued` → commit.
2. Celery → `send_delivery_queue_item(15)` → `processing` → MAX API → `sent`.

Два Beat в один тик: второй **не** захватит ту же строку 15, пока первая транзакция не завершилась; после commit строка уже `queued`, фильтр `pending` её не выбирает.

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../../документация/ПРАВИЛА_КОДА.md).

- Захват очереди только через репозиторий (`SKIP LOCKED`); идемпотентность задач Celery.
- Retry/backoff — по [`документация/RETRY_ОЧЕРЕДИ_ДОСТАВКИ.md`](../../../документация/RETRY_ОЧЕРЕДИ_ДОСТАВКИ.md); не дублировать логику API.
