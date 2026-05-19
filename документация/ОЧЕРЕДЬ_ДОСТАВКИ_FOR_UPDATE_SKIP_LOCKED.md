# Очередь доставки: реляционная таблица и `FOR UPDATE SKIP LOCKED`

## 1. Проблема

Диспетчер `dispatch_due_delivery_queue_items` (Celery Beat) периодически ищет записи в таблице `delivery_queues` со статусом `pending` и временем `scheduled_at <= now`, переводит их в `queued` и ставит в Redis задачи `send_delivery_queue_item`.

**Старая реализация** (`tasks.py`, до исправления):

1. `SELECT … WHERE status = 'pending'` **без блокировки строк**;
2. в Python: `status = 'queued'`;
3. `COMMIT`;
4. `send_task` в Celery для каждого `primary_key`.

Если одновременно работают **несколько** процессов Beat или вручную вызывается диспетчер, оба могут прочитать **один и тот же** набор `pending`-строк до commit первого. Оба пометят их `queued` и оба вызовут `send_delivery_queue_item` с **одинаковыми ID**.

**Риск:** дублированные отправки одного сообщения в одну беседу.

Это классическая гонка «прочитал → решил → записал» без координации на уровне СУБД.

## 2. Почему не только Celery / Redis

Celery и Redis — **брокер исполнения**, а не источник истины о том, *какая* бизнес-задача уже «занята». Состояние «эту доставку уже забрал диспетчер» должно жить там же, где жизненный цикл доставки: в **PostgreSQL**, в таблице `delivery_queues`.

Паттерн: **реляционная очередь** (relational queue):

| Роль | Реализация |
|------|------------|
| Очередь | Таблица `delivery_queues` |
| Сообщение в очереди | Строка с `status`, `scheduled_at`, FK на `messages` / `chats` |
| Диспетчер | SQL-транзакция с блокировкой строк |
| Исполнитель | Celery task `send_delivery_queue_item` |

Так делают многие системы (outbox, job tables, «queue in Postgres»), когда нужны ACID, аудит и одна БД с доменом.

## 3. Решение: `FOR UPDATE SKIP LOCKED`

### Суть

В **одной транзакции** диспетчер:

1. Выбирает подходящие строки с **`SELECT … FOR UPDATE SKIP LOCKED`**.
2. Сразу меняет им `status` с `pending` на `queued`.
3. Делает **`COMMIT`** — блокировки снимаются, но статус уже зафиксирован.

Только после commit в Celery отправляются задачи по `primary_key` уже захваченных строк.

### Семантика PostgreSQL

- **`FOR UPDATE`** — выбранные строки блокируются для изменения до конца транзакции; другой сеанс не может их обновить или заблокировать тем же способом без ожидания.
- **`SKIP LOCKED`** — если строка уже заблокирована другим диспетчером, этот `SELECT` **не ждёт**, а **пропускает** её и берёт следующие подходящие по `WHERE` / `ORDER BY` / `LIMIT`.

Итог:

- два Beat не делят одни и те же `primary_key`;
- нет взаимных блокировок «кто первый встал» на одной строке;
- горизонтальное масштабирование: N инстансов диспетчера забирают **разные** срезы очереди.

### Эквивалент на уровне SQL (упрощённо)

```sql
BEGIN;

SELECT primary_key
FROM delivery_queues
WHERE status = 'pending'
  AND scheduled_at <= :now
ORDER BY scheduled_at
LIMIT :batch
FOR UPDATE SKIP LOCKED;

-- в приложении: UPDATE status = 'queued' для захваченных PK

COMMIT;
```

В коде используется ORM SQLAlchemy: `.with_for_update(skip_locked=True)`.

## 4. Где это в коде

### Репозиторий

`max-backend/app/repositories/delivery_queue_repository.py` — метод **`claim_due_pending_for_dispatch`**:

- фильтр: `status == 'pending'`, `scheduled_at <= scheduled_before`;
- сортировка: `scheduled_at ASC`;
- лимит: `CELERY_DISPATCH_BATCH_SIZE`;
- `FOR UPDATE SKIP LOCKED`;
- смена статуса на `queued` + `flush` в той же сессии.

Коммит — у вызывающего (worker), чтобы граница транзакции была явной.

### Диспетчер

`max-backend/app/worker/tasks.py` — **`_dispatch_due_delivery_queue_items`**:

1. открывает сессию;
2. вызывает `claim_due_pending_for_dispatch`;
3. **`commit`**;
4. для каждого захваченного `primary_key` — `send_delivery_queue_item.delay(...)`.

Исполнитель **`send_delivery_queue_item`** обрабатывает только записи в статусе **`queued`** (переход в `processing` → отправка в MAX API). Запись, не прошедшая через диспетчер, не должна отправляться этим путём.

## 5. Жизненный цикл статусов

```text
pending ──(диспетчер, FOR UPDATE SKIP LOCKED)──► queued
                                                    │
                                                    ▼
                                              processing
                                                    │
                                    ┌───────────────┴───────────────┐
                                    ▼                               ▼
                                  sent                           failed

cancelled — терминальный (из API)
```

- **`pending`** — создано API (`send-now` / `schedule`), ждёт `scheduled_at`.
- **`queued`** — диспетчер **эксклюзивно** захватил строку, задача поставлена (или будет поставлена) в Celery.
- **`processing`** — worker начал отправку.
- **`sent` / `failed`** — результат.

## 6. Что получили

| Свойство | Эффект |
|----------|--------|
| Горизонтальное масштабирование Beat | Несколько `bot-beat` / частый cron — без пересечения по ID |
| Нет deadlock на одной строке | `SKIP LOCKED` вместо ожидания чужой блокировки |
| ACID | Статус `queued` зафиксирован до постановки в Celery |
| Прослеживаемость | Вся очередь в SQL, удобно для админ-UI и отчётов |

### Если Redis/Celery упал после commit

Строки уже **`queued`**, а задача в брокер могла не попасть. Это **не** дублирование отправки, а «зависшие» задачи. Возможное развитие (пока не реализовано): периодический **reaper**, который по TTL переводит старые `queued` без прогресса обратно в `pending` или ставит `send_delivery_queue_item` повторно.

### Дубли на этапе отправки

Один и тот же `send_delivery_queue_item` теоретически может быть доставлен брокером дважды (at-least-once). Смягчение: исполнитель принимает только `status == 'queued'`. Полная идемпотентность отправки в MAX — отдельная задача (блокировка строки на `processing` через `FOR UPDATE` в worker).

## 7. Требования к окружению

- **PostgreSQL** — `SKIP LOCKED` поддерживается (не рассчитывать на SQLite в production для worker).
- Индексы: `status`, `scheduled_at` (см. `delivery_queues` в `документация/схемы БД/max-bot-database.dbml`).

## 8. Связанные настройки

| Переменная | Назначение |
|------------|------------|
| `CELERY_QUEUE_POLL_INTERVAL_SEC` | Как часто Beat вызывает диспетчер |
| `CELERY_DISPATCH_BATCH_SIZE` | Максимум строк за один захват |

## 9. Тесты

`max-backend/tests/test_delivery_queue_claim.py` — проверка, что запрос захвата компилируется с `FOR UPDATE SKIP LOCKED` (диалект PostgreSQL).
