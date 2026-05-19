# Медиа: локальное хранилище и доставка в MAX

## Паттерн

**Local Object Storage + метаданные в PostgreSQL** — без внешнего S3.

| Слой | Реализация |
|------|------------|
| Файл на диске | `storage/uploads/YYYY/MM/DD/{uuid}.ext` |
| Метаданные | Таблица `media_assets` |
| Связь с рассылкой | `message_media_links` (N вложений) + legacy `messages.media_asset_id` |

## Загрузка `POST /media/upload`

1. Потоковая запись чанками (`MEDIA_UPLOAD_CHUNK_SIZE`, по умолчанию 64 KB).
2. Лимит размера по типу (`MEDIA_IMAGE_MAX_BYTES`, `MEDIA_VIDEO_MAX_BYTES`, …).
3. Белый список расширений + **magic bytes** (первые байты файла).
4. На диск — только UUID-имя; `original_filename` — в БД.
5. Ответ: `MediaAssetDTO` с `primary_key` для `MessageCreate.media_asset_ids[]`.

## Message API

- `MessageCreate`: непустой `text` **или** хотя бы одно вложение (`media_asset_ids`).
- Worker: `app/bot/media_delivery.py` — группировка и отправка в MAX.

## MAX API (worker)

1. `POST /uploads?type=image|video|audio|file`
2. Multipart на выданный `url` (поле `data`)
3. `POST /messages?chat_id=` с **одним** медиа-вложением и `text`

**Группировка при отправке (worker):**

| Вложения в каталоге | Поведение в MAX |
|---------------------|-----------------|
| Несколько **фото** (тип `image`) | **Одно** сообщение со всеми фото |
| Несколько **документов** (тип `file`) | По **одному** сообщению на файл (лимит API) |
| **Разные** типы (фото + docx и т.д.) | **Отдельное** сообщение на каждое вложение |

Текст рассылки прикрепляется только к первому сообщению цепочки.

Ошибка `attachment.not.ready` — файл ещё обрабатывается на стороне MAX после upload.

**Что делает worker:**
- пауза после upload (`DELIVERY_ATTACHMENT_POST_UPLOAD_DELAY_FILE`, для docx обычно 3 с);
- несколько попыток `POST /messages` с паузами (`DELIVERY_ATTACHMENT_SEND_RETRY_DELAYS`);
- при необходимости — Celery-retry с увеличенным countdown (`DELIVERY_ATTACHMENT_NOT_READY_RETRY_MIN_SECONDS`);
- token вложения кэшируется в Redis на время рассылки в **несколько чатов** (один upload на файл, не на каждую беседу).

## Docker

`docker-compose.yml` монтирует `./storage/uploads` в `bot-app` (запись) и `bot-worker` (чтение).

В git не попадают файлы: `storage/uploads/*` в `.gitignore`, остаётся `.gitkeep`.
