# DTO-контракты

## Назначение

**DTO (Data Transfer Object, объект передачи данных)** описывают **транспортный контракт
API** — форму данных, которыми клиент и сервер обмениваются по сети:

- какие поля принимает эндпоинт (ручка) на входе;
- какие поля возвращаются клиенту на выходе;
- какие поля обязательные, а какие опциональные, и какие у них ограничения.

DTO в проекте — это классы библиотеки **Pydantic** (валидация и сериализация данных).
Они **не являются ORM-моделями** (классами, отображающими строки таблиц БД) и нужны
именно для безопасной, проверяемой передачи данных между слоями. Если входные данные не
соответствуют контракту, FastAPI отклоняет запрос с кодом 422 ещё до бизнес-логики.

### Сквозные технические детали

- **`model_config = ConfigDict(extra="forbid")`** — у всех DTO запрещены «лишние» поля:
  если клиент пришлёт неизвестное поле, запрос будет отклонён. Это защищает контракт от
  опечаток и неожиданных данных.
- **`Field(...)`** — задаёт ограничения: `gt=0` (строго больше нуля), `min_length`/
  `max_length` (длина строки или списка), `default`/`default_factory` (значение по умолчанию).
- **`@field_validator` / `@model_validator`** — пользовательские проверки одного поля или
  всей модели целиком (например, запрет дублей в списке).

## Файлы и объекты

### `auth.py` — авторизация

- **`MaxInitAuthRequestDTO`** — вход для `POST /auth/max/init`.
  - `init_data: str` (`min_length=1`) — подписанная строка `initData` от MAX.
- **`MaxPasswordAuthRequestDTO`** — вход для `POST /auth/max/password` и `POST /auth/max/token`.
  - `init_data: str` (`min_length=1`) — данные `initData`.
  - `password: str` (`min_length=1`, `max_length=256`) — пароль деканата.
- **`AuthTokenDTO`** — ответ `POST /auth/max/token` (Bearer-токен для Swagger/API-клиентов).
  - `access_token: str` (`min_length=1`) — сам JWT.
  - `token_type: str` — по умолчанию `"bearer"`.
- **`AuthSessionDTO`** — ответ `GET /auth/max/me` (текущая сессия).
  - `authenticated: bool` — по умолчанию `True`.
  - `user_primary_key: int` — внутренний ключ пользователя в нашей БД.
  - `max_user_id: int` — идентификатор пользователя в MAX.
  - `is_admin: bool` — по умолчанию `False`; признак администратора.
- **`MaxInitAuthResponseDTO`** — ответ `POST /auth/max/init` и `POST /auth/max/password`.
  - `password_required: bool` — нужен ли ещё ввод пароля деканата.
  - `authenticated: bool` — по умолчанию `False`; завершён ли вход.
  - `access_token: str | None` — по умолчанию `None`; **fallback**-копия JWT в теле ответа
    для desktop MAX/браузера, где HttpOnly cookie в iframe может не сохраниться.

### `message.py` — каталог сообщений

- **`MessageMediaItemDTO`** — краткие метаданные одного вложения (для интерфейса).
  - `primary_key: int`, `original_filename: str`, `mime_type: str`,
    `max_upload_type: str`, `file_size_bytes: int`.
- **`MessageCreateRequestDTO`** — вход для `POST /messages`.
  - `author_primary_key: int | None` (`gt=0`, по умолчанию `None`) — автор сообщения.
  - `text: str` (по умолчанию `""`, `max_length=4000`) — текст сообщения.
  - `media_asset_id: int | None` (`gt=0`) — legacy-поле одиночного вложения.
  - `media_asset_ids: list[int]` (по умолчанию пустой, `max_length=10`) — список вложений.
  - Валидаторы: `media_asset_ids` без дублей и без неположительных id; одиночное
    `media_asset_id` подмешивается в начало списка (`merge_legacy_single_media`);
    требуется непустой текст **или** хотя бы одно вложение (`require_text_or_media`).
- **`MessageUpdateRequestDTO`** — вход для `PATCH /messages/{id}` (частичное обновление).
  - `text: str | None` (`max_length=4000`), `media_asset_id: int | None` (`gt=0`),
    `media_asset_ids: list[int] | None` (`max_length=10`).
  - Незаданные поля игнорируются (`exclude_unset` в сервисе); если передан
    `media_asset_ids`, он **заменяет весь** список вложений. Валидатор запрещает дубли и
    неположительные id.
- **`MessageDTO`** — ответ API по сообщению.
  - `primary_key: int`, `author_primary_key: int | None`, `text: str`.
  - `media_asset_id: int | None` (legacy, первое вложение), `media_asset_ids: list[int]`,
    `media_assets: list[MessageMediaItemDTO]` (полные метаданные вложений).

### `chat.py` — каталог чатов

- **`ChatCreateRequestDTO`** — вход для `POST /chats`.
  - `max_chat_id: int` — внешний ID беседы в MAX (ключевое поле).
  - `title: str | None` (`max_length=255`) — локальное имя для интерфейса.
  - `is_active: bool` — по умолчанию `True`; разрешена ли отправка в чат.
- **`ChatUpdateRequestDTO`** — вход для `PATCH /chats/{id}` (частичное обновление).
  - `title: str | None` (`max_length=255`), `is_active: bool | None`.
- **`ChatDTO`** — ответ API по чату.
  - `primary_key: int` (внутренний ID), `max_chat_id: int` (внешний ID MAX),
    `title: str | None`, `is_active: bool`.
- **`MaxPlatformChatDTO`** — одна беседа из MAX `GET /chats` (где состоит бот) + отметка
  о наличии в локальном каталоге. Ответ `GET /chats/from-max-platform`.
  - `max_chat_id: int`, `title: str | None`.
  - `in_catalog: bool` — есть ли беседа в локальном каталоге `chats`.
  - `catalog_primary_key: int | None` — внутренний ключ записи каталога (если есть).
  - `catalog_is_active: bool | None` — `None`, если беседы ещё нет в каталоге.

### `delivery.py` — очередь доставки

- **`DeliveryCreateRequestDTO`** — вход для `POST /deliveries/send-now` и
  `POST /deliveries/schedule`.
  - `message_primary_key: int` (`gt=0`) — ID уже созданной `Message`.
  - `chat_ids: list[int]` (`min_length=1`, `max_length=100`) — внешние `max_chat_id`
    (часто отрицательные), без дублей и без нулей (валидатор `validate_chat_ids`).
  - `source: str` (по умолчанию `"api"`, `max_length=32`) — метка источника постановки.
  - `scheduled_at: datetime | None` — плановое время; для `send-now` не требуется.
- **`DeliveryCreateResultDTO`** — ответ после постановки в очередь.
  - `message_primary_key: int` — подтверждение поставленного сообщения.
  - `queue_item_primary_keys: list[int]` — созданные/найденные `DeliveryQueue.primary_key`
    по каждому чату (в порядке запроса).
  - `scheduled_at: datetime` — нормализованное UTC-время, по которому worker отбирает задачи.
  - `created_count: int` — сколько новых строк создано.
  - `updated_count: int` — по умолчанию `0`; сколько существующих строк обновлено.
- **`DeliveryQueueItemDTO`** — расширенный срез состояния одного элемента очереди (или
  записи истории).
  - `primary_key: int` — ID самой записи (очереди или журнала).
  - `message_primary_key: int`, `chat_primary_key: int` — внутренние ссылки.
  - `max_chat_id: int` — внешний ID чата MAX (именно он уходит во внешний API).
  - `chat_title: str | None` — подпись беседы для интерфейса.
  - `text: str` — текст сообщения для удобной диагностики.
  - `scheduled_at: datetime`, `delivered_at: datetime | None` — план/факт времени.
  - `status: str`, `attempts: int`, `last_error: str | None` — состояние жизненного цикла
    и диагностика повторных попыток.
  - `source: str | None` — по умолчанию `None`; источник попытки (заполняется для
    `scope=history`).
- **`DeliveryQueuePageDTO`** — страница списка очереди/истории.
  - `items: list[DeliveryQueueItemDTO]`, `total: int` (общее число записей).

### `media.py` — загруженные файлы

- **`MediaAssetDTO`** — метаданные загруженного файла (без бинарного содержимого). Ответ
  `POST /media/upload`.
  - `primary_key: int` — он же `media_asset_id` для привязки к сообщению.
  - `original_filename: str`, `mime_type: str`, `file_size_bytes: int`,
    `max_upload_type: str` (image/video/audio/file).

### `broadcast.py` — результат рассылки

- **`BroadcastResultDTO`** — агрегированный результат стартовой/ручной рассылки. Намеренно
  маленький: внешнему слою нужна только статистика, не ORM-модели и не payload MAX API.
  - `sent: int` — сколько попыток отправки успешны.
  - `failed: int` — сколько попыток завершились ошибкой.

## Пример передачи данных (поток DTO)

1. Клиент отправляет `DeliveryCreateRequestDTO` в `POST /deliveries/send-now`.
2. FastAPI валидирует тело по DTO; при нарушении — 422 ещё до сервиса.
3. `DeliveryService` создаёт/обновляет ORM-строки `DeliveryQueue`.
4. Сервис возвращает `DeliveryCreateResultDTO`.
5. Роутер отдаёт его клиенту как JSON.

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../../../документация/ПРАВИЛА_КОДА.md).

- DTO — только транспорт; без ORM и без вызовов БД.
- Поля и ограничения синхронизировать с фронтом (`lib/validation.ts`, `mediaLimits.ts`).
- Все DTO используют `extra="forbid"` — новые поля добавляйте явно и согласованно.
- Новые поля — обновить этот README и при необходимости OpenAPI-примеры.
