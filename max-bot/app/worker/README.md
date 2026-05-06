# Фоновый слой (`worker`)

## Назначение
`worker` обрабатывает очередь доставки асинхронно, вне HTTP-запросов.

## Файлы и роли

### `celery_app.py`
- Конфигурирует Celery-приложение.
- Настраивает периодический запуск dispatch-задачи через beat.

### `tasks.py`
- `dispatch_due_delivery_queue_items`:
  1) выбирает `pending` записи, у которых `scheduled_at <= now`;  
  2) переводит их в `queued`;  
  3) ставит отдельные задачи на отправку.
- `send_delivery_queue_item`:
  1) загружает запись очереди + связи `chat/message`;  
  2) отправляет текст в MAX API;  
  3) обновляет статус записи;  
  4) пишет запись в `BroadcastLog`.

## Состояния очереди
- `pending` -> `queued` -> `processing` -> `sent` / `failed`
- `cancelled` — терминальное состояние, в отправку не идет.

## Пример
Запись `DeliveryQueue(id=15)` стала due -> dispatch ставит задачу -> worker отправляет -> если успех, `status=sent` и `delivered_at` заполнен.
