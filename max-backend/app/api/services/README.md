# Сервисы (бизнес-логика, use-case слой)

## Назначение каталога

Каталог `app/api/services` содержит **сервисы** — классы с бизнес-логикой (правилами
предметной области). «Use-case слой» означает, что каждый метод сервиса реализует один
прикладной сценарий («войти по паролю», «поставить сообщение в очередь», «загрузить
файл»). Сервис намеренно **не знает про HTTP**: он не импортирует роутеры, не возвращает
HTTP-ответы и в норме не оперирует объектами FastAPI. Вместо этого он принимает
простые аргументы и DTO, работает через **репозитории** (объекты доступа к базе данных,
живут в `app/repositories`) и внешние клиенты, а наружу отдаёт DTO или бросает доменные
исключения.

Сервисы создаёт и передаёт в роутеры **DI-контейнер Dishka** (внедрение зависимостей):
в обработчике роутера сервис объявляется как `service: FromDishka[ChatService]`, а
контейнер сам соберёт его со всеми репозиториями и клиентами на время запроса.

### Базовые термины

- **`AsyncSession`** — асинхронная сессия SQLAlchemy: единица работы с БД в рамках одного
  HTTP-запроса (транзакция, `flush`/`commit`). Передаётся в сервис при создании.
- **Доменное исключение** — специальный класс-ошибка (например, `NotFoundException`,
  `ValidationException`), который сервис бросает вместо возврата HTTP-кода. Превращение
  в HTTP-ответ происходит позже, в [`exception_handlers.py`](../exception_handlers.py).
- **DTO** — Pydantic-модель данных запроса/ответа (см. [`dto/`](../dto/README.md)).
- **ORM-модель** — класс, отображающий строку таблицы БД (например, `User`, `Chat`).

> Примечание: файл `__init__.py` в каталоге пустой — он лишь делает каталог
> Python-пакетом. Каждый сервис импортируется напрямую из своего модуля.

---

## `AuthService` (`auth_service.py`)

Оркестрация входа и сессии: проверка `initData` MAX, пароль деканата, выпуск и отзыв JWT.
Сам пароль не хранит — сверяет с SHA-256 из настроек. Связанные модули: `app/core/security`
(проверка HMAC-подписи `initData`), `JwtTokenService` (выпуск/декодирование JWT),
`PasswordAttemptGuard` (защита от перебора пароля), `TokenRevocationStore` (denylist
отозванных токенов), `AuthUserCacheRepository` (кэш пользователя в Redis).

Пояснения к терминам:
- **`initData`** — строка с данными пользователя, которую MAX передаёт мини-приложению,
  подписанная по алгоритму **HMAC** (код подлинности на основе секрета). Проверка подписи
  гарантирует, что данные не подделаны.
- **JWT** — подписанный токен сессии; внутри хранит `sub` (внутренний ключ пользователя),
  `max_user_id`, `jti` (идентификатор токена) и `exp` (срок действия).
- **Fast path** — «быстрый путь»: попытка собрать пользователя из Redis-кэша без запроса
  в PostgreSQL.
- **detached / merge(load=False)** — приёмы SQLAlchemy, позволяющие «прицепить» объект,
  собранный вручную из кэша, к сессии без обращения к базе.

| Метод | Назначение |
|-------|------------|
| `get_current_user(token)` | Главный вход авторизации. Декодирует JWT; проверяет наличие/тип `jti` и `exp`; проверяет denylist (отозван ли токен); грузит `User` (fast path); проверяет активность; кладёт id в контекст запроса (`set_current_user_id`). Невалидный/просроченный/отозванный токен → `HTTPException 401` |
| `_load_user_fast_path(pk)` | Загрузка `User`: сперва из Redis-кэша → `merge(load=False)`; если кэша нет — `SELECT` по `primary_key` из БД и запись в кэш. Если Redis недоступен — предупреждение в лог и переход к БД. Если в кэше `password_verified=false` — снимок считается устаревшим и удаляется |
| `_rebuild_user_from_cache(cached)` | Статический метод: собирает **detached** `User` из Redis-снимка (`set_committed_value` по полям + `make_transient_to_detached`), чтобы `merge(load=False)` прошёл без `SELECT` |
| `_refresh_user_cache(user)` | Сбрасывает устаревший Redis-снимок и записывает актуальные поля `User` |
| `_ensure_user_is_active(user)` | Если `password_verified=false` — бросает `UserNotActiveException` (аналог «учётка не активна» → 403) |
| `authenticate_init_data(init_data)` | Вход по `initData`: upsert пользователя; JWT выдаётся **только** если `password_verified` уже `true` в БД (иначе ответ `password_required=true`). Обновляет `last_login_at` и кэш. Возвращает кортеж `(MaxInitAuthResponseDTO, IssuedAccessToken | None)` |
| `authenticate_with_password(init_data, password)` | Проверка пароля деканата: guard `assert_can_attempt` → `verify_dean_password`; при неудаче `record_failure` + `InvalidDeanPasswordException`; при успехе `record_success`, выставляет `password_verified=true`, обновляет кэш и возвращает новый `IssuedAccessToken` |
| `session_from_user(user)` | Формирует `AuthSessionDTO` для `GET /auth/max/me` без обращения к БД (включает флаг `is_admin` через `settings.is_admin_max_user_id`) |
| `revoke_access_token(token)` | Выход: заносит `jti` в denylist (`revoke`), сбрасывает `password_verified=false`, чистит Redis-кэш. Идемпотентно: невалидный токен молча игнорируется |
| `_upsert_user_from_init_data(init_data)` | Валидирует `initData` (HMAC); ищет/создаёт `User` по `max_user_id`; синхронизирует `username` и `display_name`. Невалидные данные → `InvalidInitDataException` |
| `_issue_token(user)` | Выпускает access-JWT с claims `sub` (внутренний ключ) и `max_user_id` |

**Доменные исключения сервиса** (перехватываются в `exception_handlers.py`):
`InvalidInitDataException` (→401), `InvalidDeanPasswordException` (→401),
`UserNotActiveException` (→403), `PasswordAttemptBlockedException` (→429, с заголовком
`Retry-After`). Контекст запроса (текущий пользователь) — `app/core/request_context.py`.

---

## `MessageService` (`message_service.py`)

Бизнес-логика каталога сообщений рассылки: текст и до 10 вложений (`media_assets`),
проверка автора и прав на удаление. Вложения связываются через таблицу-связку
(`MessageMediaLink`), при этом поддерживается «legacy»-поле одиночного вложения
`media_asset_id` (первое вложение списка).

| Метод | Назначение |
|-------|------------|
| `create(payload)` | Создаёт сообщение. Проверяет существование `author_primary_key` (если задан) и всех `media_asset_ids`; создаёт `Message`; перезаписывает связи вложений; возвращает `MessageDTO` |
| `get(primary_key)` | Возвращает одно сообщение с подгруженными вложениями; нет — `NotFoundException` |
| `list()` | Список всех сообщений каталога с метаданными вложений |
| `update(primary_key, payload)` | Частичное обновление (`exclude_unset`). Обновляет текст; если переданы `media_asset_ids` — заменяет весь список вложений (или единичное `media_asset_id`). Запрещает пустое сообщение без текста и без вложений (`ValueError` → 422) |
| `delete(primary_key, *, actor_user_primary_key, actor_max_user_id)` | Удаление с проверкой прав (`_can_delete_message`): можно автору или администратору. Снимает связанные записи очереди (`delete_by_message_primary_key`) и broadcast-ссылки (`detach_message`) |
| `_replace_media_links(message_pk, ids)` | Перезаписывает связи вложений через `MessageMediaLinkRepository` (без lazy-load коллекции, что небезопасно в async) и обновляет legacy `media_asset_id` |
| `_ensure_media_assets_exist(ids)` | Проверяет, что все id вложений есть в `media_assets`; иначе `InvalidMediaAssetException` |
| `_can_delete_message(message, actor_pk, actor_max_id)` | `true`, если actor — администратор (`is_admin_max_user_id`) либо автор сообщения |
| `_ordered_media_assets(message)` | Статический: возвращает уже загруженные (через `selectinload`) вложения в порядке `sort_order`, без неявного lazy-load |
| `_collect_media_ids(message)` | Список `primary_key` упорядоченных вложений |
| `format_history_display_text(message)` | Текст сообщения + имена файлов вложений (через ` · `) для колонки «Сообщение» в истории (`scope=history`). Используется в `DeliveryService` |
| `_to_dto(message)` | Собирает `MessageDTO` (включая `media_assets`, `media_asset_ids` и legacy `media_asset_id`) |

**Доменные исключения:** `InvalidAuthorException` (→422), `InvalidMediaAssetException`
(→422), `MessageDeleteForbiddenException` (→403). Зависит от репозиториев `Message`,
`MessageMediaLink`, `User`, `DeliveryQueue`, `Broadcast`, `MediaAsset` и от `Settings`.

---

## `ChatService` (`chat_service.py`)

Локальный каталог чатов (таблица `chats`) и интеграция со списком бесед MAX через
`MaxApiClient` (HTTP-клиент внешнего MAX API).

| Метод | Назначение |
|-------|------------|
| `create(payload)` | Создаёт локальный `Chat` по внешнему `max_chat_id`. Проверяет дубликат `max_chat_id` (иначе `ValidationException`); возвращает `ChatDTO` |
| `get(primary_key)` | Читает `Chat` по внутреннему ключу; нет — `NotFoundException` |
| `list_catalog()` | Все локальные чаты (упорядочены по `primary_key`) — цели доставки |
| `list_platform_bot_chats()` | Снимок бесед из MAX API, где состоит бот, с флагом `in_catalog` и ссылкой на локальную запись. При недоступности MAX (`httpx.ConnectError`) → `MaxPlatformUnavailableException`. Дубли по `max_chat_id` отсеиваются |
| `update(primary_key, payload)` | Частичное обновление `title`/`is_active` (`exclude_unset`); нет записи — `NotFoundException` |
| `delete(primary_key)` | Безвозвратное удаление: сперва бот выходит из беседы в MAX (`_leave_max_chat`), затем чистится очередь (`delete_by_chat_primary_key`) и сама запись |
| `_leave_max_chat(max_chat_id)` | Выводит бота из беседы (`MaxApiClient.leave_chat`). Идемпотентно: 403/404 (бот уже не участник) — не ошибка; при сетевом сбое — `MaxPlatformUnavailableException`, чтобы не удалить локальную запись преждевременно |
| `_to_dto(chat)` | Статический: собирает `ChatDTO` |

Наполнение каталога — автоматическое: Celery beat-задача `sync_bot_chats_into_catalog`
(только добавление). Зависит от репозиториев `Chat`, `DeliveryQueue`, клиента `MaxApiClient`
и хелперов `extract_chat_id` / `extract_chat_title` (`app/bot/max_chat_payload`).

---

## `DeliveryService` (`delivery_service.py`)

Постановка сообщений в очередь доставки (`DeliveryQueue`) и мониторинг её состояния.
Очередь — это таблица «что и куда отправить и когда»; фоновый worker отбирает «созревшие»
строки и отправляет их в MAX.

| Метод | Назначение |
|-------|------------|
| `create_immediate_deliveries(message_primary_key, chat_ids, source)` | Немедленная отправка: вызывает `schedule` с `scheduled_at = now(UTC)` |
| `create_scheduled_deliveries(..., scheduled_at)` | Отложенная отправка: требует `scheduled_at` (иначе `ValidationException`); не более 100 `chat_ids`; время должно быть в будущем не ближе `delivery_schedule_min_future_seconds` |
| `schedule(message_primary_key, chat_ids, source, scheduled_at)` | Ядро постановки. Проверяет `Message`; резолвит чаты (`_ensure_chats_exist`); для каждой пары (message, chat) либо создаёт строку (`pending`), либо обновляет существующую: `pending` → меняет только время; `sent`/`failed`/`cancelled` → сброс в `pending` (обнуляет `attempts`, `last_error`, `delivered_at`); `queued`/`processing` → `ValidationException` (уже в обработке). Возвращает `DeliveryCreateResultDTO` с `created_count`/`updated_count` |
| `cancel_delivery_queue_item(queue_item_primary_key)` | Если статус не `sent` — переводит в `cancelled`; возвращает актуальное состояние через `get_delivery_queue_item` |
| `get_delivery_queue_item(queue_item_primary_key)` | Состояние одного элемента очереди с подгруженными `chat` и `message`; нет — `NotFoundException` |
| `list_delivery_queue_page(skip, limit, *, scope)` | Постранично. `scope="queue"` — активная очередь (ближайшие сверху); `scope="history"` — журнал из `broadcast_logs` (через `_broadcast_log_to_dto`). Возвращает `DeliveryQueuePageDTO` (`items` + `total`) |
| `_ensure_chats_exist(max_chat_ids)` | Проверяет, что все `max_chat_id` есть в каталоге и включены (`is_active`). Отсутствующие/выключенные → `ValidationException` с подсказкой добавить их на странице «Беседы» |
| `_to_dto(queue_item)` | Статический: `DeliveryQueueItemDTO` из строки очереди (с `max_chat_id`, `chat_title`, `text` сообщения, `attempts`, `last_error`) |
| `_broadcast_log_to_dto(log, message, chat)` | Статический: превращает запись журнала `broadcast_logs` в `DeliveryQueueItemDTO` (статус `sent`/`failed`, текст через `MessageService.format_history_display_text`, поле `source`) |

Зависит от репозиториев `Chat`, `Message`, `DeliveryQueue`, `Broadcast` и `Settings`.
Бросает `NotFoundException` (→404) и `ValidationException` (→422).

---

## `MediaService` (`media_service.py`)

Приём загружаемого файла, валидация MIME/размера, потоковое сохранение на диск и запись
строки `MediaAsset` в БД. Использует `LocalMediaStorage` (хранилище в каталоге
`storage/uploads`) и набор валидаторов из `app/storage/media_validation`.

| Метод | Назначение |
|-------|------------|
| `upload(upload: UploadFile)` | Проверяет имя файла; определяет расширение и `max_upload_type` (image/video/audio/file); вычисляет лимит размера для типа; потоково пишет файл (`save_stream`) с контролем `max_bytes`; повторно валидирует по заголовку файла (`validate_uploaded_file`) — при ошибке удаляет частично записанный файл; создаёт `MediaAsset`; возвращает `MediaAssetDTO` |
| `_to_dto(asset)` | Статический: собирает `MediaAssetDTO` |

**Доменное исключение:** `MediaUploadValidationError`. В `exception_handlers.py` оно
маппится в 413 (если в тексте «превышает»/«exceeds» — файл слишком большой) или иначе в 400.
Лимиты берутся из настроек: `media_image_max_bytes`, `media_video_max_bytes`,
`media_audio_max_bytes`, `media_file_max_bytes`, размер чанка — `media_upload_chunk_size`.

---

## `BroadcastService` (`broadcast_service.py`)

Минимальный use-case стартовой рассылки: получить беседы из MAX API, отправить в каждую
сообщение и сохранить результат. Не знает про FastAPI/Docker/DI, поэтому легко тестируется.

| Метод | Назначение |
|-------|------------|
| `broadcast_to_chat(initiated_by, chat_id, text, source)` | Отправка в один чат: ждёт слот `SimpleRateLimiter` (ограничитель частоты исходящих к MAX); вызывает `MaxApiClient.send_chat_message`; при `httpx.HTTPError` помечает попытку как `failed`; пишет результат в `BroadcastLog`; возвращает `BroadcastResultDTO(sent, failed)` |
| `broadcast_startup_message(text)` | Стартовая рассылка: запрашивает список чатов (`get_chats`); извлекает `chat_id` из каждого элемента (`extract_chat_id`); для валидных вызывает `broadcast_to_chat(source="startup")`; агрегирует суммарные `sent`/`failed` |

Зависит от `MaxApiClient`, `SimpleRateLimiter`, `AsyncSession` и `BroadcastRepository`.
Вызывается из `broadcast_router` (с фиксированным текстом «Ручной запуск рассылки.»).

---

## Тесты

- `tests/test_jwt_token_service.py` — проверки выпуска/декодирования JWT.
- `tests/test_password_attempt_guard.py` — проверки защиты от перебора пароля.

Сверка auth-архитектуры: [`docs/AUTH_REQUIREMENTS.md`](../../../docs/AUTH_REQUIREMENTS.md).

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../../../документация/ПРАВИЛА_КОДА.md).

- Сервис не импортирует FastAPI; не возвращает `Response`/`HTTPException` (исключение —
  низкоуровневые 401 в `AuthService.get_current_user`, тесно связанные с протоколом Bearer).
- Бизнес-ошибки — доменные исключения с понятным `detail`; маппинг в HTTP — только в
  `exception_handlers.py`.
- `AuthService.get_current_user`: Redis → detached rebuild → `merge(load=False)` → БД;
  контекст текущего пользователя — `set_current_user_id`.
- Docstring на нетривиальных методах; новые use-case — тест в `tests/` при нетривиальной логике.
