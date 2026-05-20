# Интеграция с MAX (`bot`)

## Назначение

Адаптеры внешней платформы MAX (anti-corruption layer). Бизнес-слои не делают прямых HTTP-запросов.

## Файлы

| Файл | Роль |
|------|------|
| `client.py` | `MaxApiClient`: чаты, upload, `POST /messages`, сборка payload вложений |
| `media_delivery.py` | Upload + паузы + группировка вложений (один/несколько сообщений MAX) |
| `long_polling.py` | Опциональный входящий polling (`MAX_LONG_POLLING_ENABLED`) |

## `MaxApiClient`

- `get_chats()` — список бесед бота.
- `request_upload_slot(type)` → `POST /uploads?type=image|video|audio|file`.
- `upload_file_multipart(url, path)` — multipart на CDN MAX.
- `upload_local_media_and_build_attachment` — полный цикл; payload для image/file = **полный JSON upload** (см. документацию MAX).
- `send_chat_message(chat_id, text, attachments?)` — отправка сообщения.

## `media_delivery.py`

Правила отправки нескольких вложений из каталога Message:

| Вложения | Сообщений в MAX |
|----------|-----------------|
| Все `image` | 1 (все фото вместе) |
| Все `file` | По 1 на файл |
| Разные типы | По 1 на вложение |

Текст рассылки — только в первом сообщении цепочки. Token вложений кэшируется в Redis при рассылке в несколько чатов.

Подробно: [`документация/МЕДИА_И_STORAGE.md`](../../../документация/МЕДИА_И_STORAGE.md).

## Поток доставки

`tasks._send_message_via_max` → `deliver_message_with_media_to_chat` → `MaxApiClient` → обновление `DeliveryQueue` + `BroadcastLog`.

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../../документация/ПРАВИЛА_КОДА.md).

- Клиент MAX — тонкая обёртка HTTP; rate limit и группировка медиа — в `media_delivery.py`, не в роутерах.
- Ошибки MAX пробрасывать наверх для retry в worker; не глотать исключения без логирования.
