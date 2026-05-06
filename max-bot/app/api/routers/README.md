# Роутеры (HTTP-слой)

## Назначение
Роутер — это контроллер API. Он:
- принимает HTTP-запрос;
- валидирует данные через DTO;
- вызывает сервис;
- переводит сервисные ошибки в HTTP-коды.

## Роутеры и ручки

### `broadcast_router.py`
- `POST /broadcast/startup`
  - Ручной запуск стартовой рассылки.
  - Возвращает агрегат: `sent/failed`.

### `message_router.py`
- `POST /messages` — создать Message.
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
- `POST /deliveries/schedule` — поставить Message в очередь на будущее время.
- `POST /deliveries/{id}/cancel` — отменить элемент очереди.
- `GET /deliveries/{id}` — статус одного элемента очереди.
- `GET /deliveries` — список очереди.

## Пример сквозного сценария
1. `POST /messages` -> получаем `message_primary_key`.
2. `POST /deliveries/schedule` с `chat_ids` -> создаются queue-записи.
3. `GET /deliveries/{id}` -> видим переходы статуса.

## Обмен с другими слоями
- Вход: HTTP JSON -> DTO.
- Выход: DTO -> HTTP JSON.
- Логика: только в сервисах, не в роутерах.
