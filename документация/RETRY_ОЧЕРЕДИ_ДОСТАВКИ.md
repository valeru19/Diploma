# Retry и exponential backoff для доставки

## Проблема

При временной ошибке MAX API (сеть, 5xx, 429, `attachment.not.ready`) запись сразу получала `failed` — рассылка терялась.

## Решение

Celery-задача `send_delivery_queue_item` с `bind=True` и `max_retries=DELIVERY_MAX_RETRIES` (по умолчанию 5).

### Когда повторяем

- `httpx.TransportError`
- HTTP `429`, `502`, `503`, `504`
- HTTP `400` с `code: attachment.not.ready`

### Когда не повторяем

- Неактивный чат, 4xx (кроме `attachment.not.ready`) — сразу `failed`.

### Синхронизация с БД

| Этап | `delivery_queues.status` | `attempts` |
|------|------------------------|------------|
| Старт попытки | `processing` | +1 |
| Временная ошибка | `retrying` | уже увеличен |
| Успех | `sent` | — |
| Исчерпаны retry | `failed` | — |

### Backoff + jitter

```text
countdown = min(DELIVERY_RETRY_BACKOFF_MAX_SECONDS, 2^retries + random(0..1))
```

Пример: ~1 с → 2 с → 4 с → 8 с → 16 с (потолок 300 с из конфига).

Jitter снижает «грохот стада» при массовом retry.

### Переменные окружения

- `DELIVERY_MAX_RETRIES` — число повторов Celery.
- `DELIVERY_RETRY_BACKOFF_MAX_SECONDS` — максимальная пауза между попытками.
