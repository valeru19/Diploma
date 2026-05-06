# Интеграция с MAX (`bot`)

## Назначение
Директория `bot` содержит адаптеры взаимодействия с внешней платформой MAX.

## Основные элементы

### `client.py` -> `MaxApiClient`
Методы:
- `get_chats()` — получить список чатов, куда добавлен бот.
- `send_chat_message(chat_id, text)` — отправить текст в конкретный чат.
- `aclose()` — закрыть HTTP-клиент.

Роль в архитектуре:
- это внешний шлюз приложения (anti-corruption layer);
- бизнес-слои не делают прямые HTTP-запросы, а работают через этот клиент.

### `long_polling.py`
- `run_long_polling(token)` — опциональный режим входящих событий.
- Включается через конфиг в `main.py` при старте приложения.

## Пример потока
`DeliveryWorker` -> берет `chat.max_chat_id` и `message.text` -> вызывает `MaxApiClient.send_chat_message(...)` -> по результату обновляет `DeliveryQueue` и пишет `BroadcastLog`.
