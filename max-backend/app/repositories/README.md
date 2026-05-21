# Репозитории (`repositories`)

## Назначение
Репозитории инкапсулируют работу с ORM и SQL-запросами.

Смысл слоя:
- сервисы не пишут SQL/ORM-логику вручную;
- правила доступа к данным централизованы.

## Состав

### `base_repository.py`
- Базовый generic-репозиторий.
- Содержит CRUD и вспомогательные операции поиска/фильтрации.

### Конкретные репозитории
- `BroadcastRepository` — таблица `broadcast_logs`; `list_history_paginated` — страница для `GET /deliveries?scope=history` (join Message, Chat).
- `ChatRepository` — таблица `chats`.
- `MessageRepository` — таблица `messages`.
- `DeliveryQueueRepository` — таблица `delivery_queues`; метод `claim_due_pending_for_dispatch` (диспетчер worker, `FOR UPDATE SKIP LOCKED`).
- `UserRepository` — таблица `users`.

## Типовые операции
- `create/get_by_id/update/delete`
- `create_many`
- `find_many_by_conditions`
- `exists`
- `get_by_id_with_relations`

## Пример использования в сервисе
`DeliveryService.schedule()`:
1) через `MessageRepository` проверяет, что Message существует;  
2) через `ChatRepository` резолвит/создает чаты;  
3) через `DeliveryQueueRepository` создает записи очереди.

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../../документация/ПРАВИЛА_КОДА.md).

- Только SQL/ORM; без JWT, без Pydantic DTO.
- Сложные запросы (очередь) — один метод репозитория с docstring (`FOR UPDATE SKIP LOCKED` и т.д.).
- `AuthUserCacheRepository` — сериализация для fast path, без бизнес-правил пароля.
