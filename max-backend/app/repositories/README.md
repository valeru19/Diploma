# Репозитории (`repositories`)

## Что это за каталог и зачем он нужен

Каталог `repositories` реализует **слой доступа к данным** (паттерн «Репозиторий»).
Репозиторий — это объект, который инкапсулирует (прячет внутри себя) всю работу с
базой данных: формирование SQL-запросов и обращение к ORM. Сервисы и роутеры
просто вызывают понятные методы вроде `create`, `get_by_id`, `list_with_media`, а
как именно это превращается в SQL — их не касается.

Термины простыми словами:

- **ORM** (SQLAlchemy) — библиотека, отображающая строки таблиц на объекты Python.
- **Сессия** (`AsyncSession`) — рабочая единица общения с базой в рамках запроса;
  внутри неё копятся изменения и затем фиксируются (`commit`) или откатываются.
  Важно: репозитории **не** делают `commit` — этим управляет вышестоящий код
  (провайдер сессии `get_session` или сервис).
- **`flush`** — отправка накопленных изменений в базу в пределах транзакции (без
  окончательной фиксации); после `flush` база, например, присваивает новой строке
  её `primary_key`.
- **`refresh`** — перечитывание объекта из базы, чтобы подтянуть значения, которые
  проставила сама БД (автоинкремент, временны́е метки).
- **Generic / `TypeVar`** — обобщённый тип: базовый репозиторий написан один раз
  для «любой модели `T`», а конкретные репозитории подставляют свою модель.
- **Eager loading** (`selectinload`) — «жадная» предзагрузка связанных данных
  заранее, отдельным запросом. В асинхронном коде это обязательно: иначе
  «ленивая» (по требованию) подгрузка связи приведёт к ошибке.

### Смысл слоя

- Сервисы не пишут SQL/ORM-логику вручную — она сосредоточена в одном месте.
- Правила доступа к данным централизованы и переиспользуются.
- Сложные запросы (например, очередь доставки) живут в одном методе с понятным
  docstring, а не разбросаны по сервисам.

### Место в архитектуре

Репозитории находятся **между** моделями (`app/models`) и сервисами
(`app/api/services`). Снизу — таблицы и ORM-классы; репозитории читают и пишут их;
сверху сервисы используют репозитории для реализации бизнес-сценариев.
Репозитории получают сессию БД и сами модели через DI-контейнер (`app/core/container.py`).

---

## Состав каталога

### `base_repository.py` — базовый generic-репозиторий

Класс **`BaseRepository[T]`** — обобщённый родитель для всех конкретных
репозиториев. В конструктор получает класс модели (`model: type[T]`) и
предоставляет богатый набор готовых операций. Все методы принимают первым
аргументом `session: AsyncSession` и **не** делают `commit` (фиксация — за
вызывающим кодом). Внутри ведётся логирование через общий логгер.

#### Базовые CRUD-операции

CRUD — Create / Read / Update / Delete («создать / прочитать / изменить / удалить»).

- **`get_by_id(session, primary_key, raise_if_not_found=True) -> T | None`** —
  получить объект по первичному ключу. Если не найден и `raise_if_not_found=True`,
  бросает `NotFoundException`; иначе возвращает `None`.
- **`get_by_id_with_relations(session, primary_key, relations=None, raise_if_not_found=True)`** —
  то же, но с предзагрузкой указанных связей через `selectinload`.
- **`create(session, **kwargs) -> T`** — создаёт объект из переданных полей,
  делает `flush` и `refresh` (чтобы получить `primary_key` и значения по
  умолчанию), возвращает созданный объект.
- **`update(session, primary_key, **kwargs) -> T | None`** — находит объект и
  присваивает переданные поля (только существующие и не равные `None`), затем
  `flush`/`refresh`. Возвращает `None`, если объект не найден.
- **`delete(session, primary_key) -> bool`** — удаляет объект; возвращает `True`,
  если удалил, и `False`, если не нашёл.
- **`delete_many(session, primary_keys) -> int`** — массовое удаление по списку
  ключей одним `DELETE ... WHERE primary_key IN (...)`; возвращает число удалённых
  строк.

#### Поиск и фильтрация

- **`find_by_field(session, field_name, value, raise_if_not_found=False) -> T | None`** —
  найти один объект по значению поля.
- **`find_many_by_field(session, field_name, value) -> list[T]`** — найти все
  объекты по значению поля.
- **`find_by_conditions(session, conditions, raise_if_not_found=False) -> T | None`** —
  найти один объект по словарю условий `{поле: значение}` (объединяются по `AND`).
- **`find_many_by_conditions(session, conditions) -> list[T]`** — найти все
  объекты по нескольким условиям; поддерживает как одиночное значение, так и
  список/кортеж/множество значений (тогда строится условие `IN`).

#### Пагинация, сортировка и подсчёт

Пагинация — постраничная выдача: `skip` (сколько пропустить) и `limit` (сколько
вернуть).

- **`get_paginated(session, skip=0, limit=100, order_by=None, order_desc=False, filters=None, relations=None) -> tuple[list[T], int]`** —
  страница объектов плюс общее количество. Поддерживает фильтры (значение или
  список для `IN`), предзагрузку связей, сортировку по полю в нужном направлении.
- **`count(session, filters=None) -> int`** — подсчёт количества объектов с учётом
  фильтров.
- **`exists(session, conditions) -> bool`** — проверка существования объекта по
  условиям (через `COUNT > 0`).
- **`get_all(session, relations=None, order_by=None, order_desc=False) -> list[T]`** —
  все объекты с опциональной предзагрузкой связей и сортировкой.
- **`search(session, search_term, search_fields, skip=0, limit=100) -> tuple[list[T], int]`** —
  текстовый поиск по нескольким полям через `ILIKE` (без учёта регистра),
  объединение условий по `OR`, с пагинацией и общим количеством.

#### Массовые операции

- **`create_many(session, objects_data) -> list[T]`** — создать сразу несколько
  объектов из списка словарей (`add_all` + `flush` + `refresh` каждого).
- **`update_many(session, conditions, updates) -> int`** — массовое обновление по
  условиям одним `UPDATE`; возвращает число обновлённых строк.

---

### `sqlalchemy_result.py` — типобезопасная работа с результатом DML

Маленькая утилита для операций изменения данных (DML — Data Manipulation Language:
`UPDATE`/`DELETE`).

- **`rows_affected(result) -> int`** — возвращает количество затронутых строк
  (`rowcount`) после `UPDATE`/`DELETE`. Технически приводит результат к
  `CursorResult` (статический анализатор типизирует его как `Result[Any]`), а при
  `rowcount = None` возвращает `0`. Используется в репозиториях, где нужно знать,
  сколько строк изменилось.

---

### Конкретные репозитории

Все они наследуются от `BaseRepository[<Модель>]`, поэтому уже имеют весь набор
CRUD/поиска, описанный выше, и добавляют свои специализированные методы.

#### `UserRepository` — таблица `users`

Файл [`user_repository.py`](./user_repository.py). Репозиторий пользователей.
Собственных методов не добавляет — пользуется базовым набором (создание/поиск
пользователя по `max_user_id` через `find_by_field` и т. п.).

#### `ChatRepository` — таблица `chats`

Файл [`chat_repository.py`](./chat_repository.py). Репозиторий бесед. Тоже опирается
на базовый набор (резолвинг/создание чата по `max_chat_id`, листинг и т. д.).

#### `MessageRepository` — таблица `messages`

Файл [`message_repository.py`](./message_repository.py). Репозиторий сообщений.
Специализирован на предзагрузке вложений, чтобы в асинхронном коде безопасно
обращаться к `media_links` и `media_asset`. Для этого определена константа загрузки
`_MESSAGE_MEDIA_LOAD` (`selectinload` для `media_links → media_asset` и для
legacy-поля `media_asset`).

- **`list_with_media(session) -> list[Message]`** — все сообщения с
  предзагруженными вложениями, отсортированные по `primary_key` (через
  `scalars().unique()`, чтобы избежать дублей из-за join).
- **`get_with_media(session, primary_key) -> Message | None`** — одно сообщение по
  ключу с предзагруженными вложениями.

#### `MediaAssetRepository` — таблица `media_assets`

Файл [`media_asset_repository.py`](./media_asset_repository.py). Репозиторий
загруженных медиафайлов.

- **`count_existing_ids(session, media_asset_ids) -> int`** — считает, сколько из
  переданных ID реально существует в базе (через `COUNT ... WHERE primary_key IN`).
  Пустой список даёт `0`. Применяется для проверки, что все указанные вложения
  существуют, прежде чем привязать их к сообщению.

#### `MessageMediaLinkRepository` — таблица `message_media_links`

Файл [`message_media_link_repository.py`](./message_media_link_repository.py).
Репозиторий связей «сообщение ↔ вложение»; порядок задаётся полем `sort_order`.

- **`delete_by_message_primary_key(session, message_primary_key) -> int`** —
  удаляет все связи вложений конкретного сообщения; возвращает число удалённых
  строк.
- **`replace_for_message(session, *, message_primary_key, media_asset_ids) -> None`** —
  атомарно перезаписывает список вложений сообщения: сначала удаляет старые связи,
  затем создаёт новые в порядке списка (`sort_order = индекс`), и делает `flush`.
  `commit` — за вызывающим сервисом.

#### `DeliveryQueueRepository` — таблица `delivery_queues`

Файл [`delivery_queue_repository.py`](./delivery_queue_repository.py). Репозиторий
реляционной очереди доставки — самый «насыщенный» из конкретных. В модуле объявлены
наборы статусов и тип области выборки:

- `QUEUE_STATUSES = ("pending", "queued", "processing", "retrying")` — «активные»
  записи;
- `HISTORY_STATUSES = ("sent", "cancelled", "failed")` — завершённые записи;
- `DeliveryListScope` — литеральный тип `"queue" | "history"`.

Методы:

- **`delete_by_message_primary_key(session, message_primary_key) -> int`** —
  удаляет элементы очереди указанного сообщения; возвращает число удалённых строк.
- **`delete_by_chat_primary_key(session, chat_primary_key) -> int`** — то же по
  чату.
- **`get_items_paginated(session, *, skip, limit, scope) -> tuple[list[DeliveryQueue], int]`** —
  страница очереди или истории (по `scope`). Предзагружает связи `chat` и `message`
  (`selectinload`). Сортировка: для `queue` — по `scheduled_at` по возрастанию
  (ближайшие сверху); для `history` — по `delivered_at` по убыванию (с `nulls_last`),
  затем по `scheduled_at` по убыванию. Также возвращает общее количество.
- **`claim_due_pending_for_dispatch(session, *, scheduled_before, limit) -> list[DeliveryQueue]`** —
  ключевой метод диспетчера: **атомарный захват** «созревших» задач. Подробно
  разобран ниже.

##### Как работает `claim_due_pending_for_dispatch` и зачем `FOR UPDATE SKIP LOCKED`

Проблема: над одной очередью могут одновременно работать несколько процессов
(beat/worker Celery). Без защиты двое могли бы выбрать одну и ту же строку и
отправить сообщение дважды.

Решение — приём PostgreSQL **`FOR UPDATE SKIP LOCKED`**:

- `FOR UPDATE` — заблокировать выбранные строки на время транзакции (другие не
  смогут их изменить);
- `SKIP LOCKED` — **пропустить** строки, уже заблокированные другим сеансом, не
  ожидая их освобождения.

Метод в одной транзакции:

1. Выбирает записи со статусом `pending` и `scheduled_at <= scheduled_before`,
   упорядоченные по `scheduled_at`, в количестве `limit`, с
   `with_for_update(skip_locked=True)`. Каждый воркер получает **свой**, не
   пересекающийся с другими набор строк.
2. Переводит захваченные строки в статус `queued` (и делает `flush`, если что-то
   захвачено).

`commit` выполняет вызывающий код (например, `app/worker/tasks.py`), после чего
блокировки снимаются, а уже переведённые в `queued` строки другие диспетчеры не
увидят. Метод требует PostgreSQL (поддержка `SKIP LOCKED`); таблица
`delivery_queues` выступает как надёжная реляционная очередь.

#### `BroadcastRepository` — таблица `broadcast_logs`

Файл [`broadcast_repository.py`](./broadcast_repository.py). Репозиторий журнала
рассылки. Объявляет тип строки истории
`BroadcastHistoryRow = tuple[BroadcastLog, Message | None, Chat | None]`.

- **`detach_message(session, message_primary_key) -> int`** — обнуляет
  `message_primary_key` во всех логах удаляемого сообщения (`UPDATE ... SET
  message_primary_key = NULL`). Так лог сохраняется как исторический факт, даже
  если само сообщение удалили; возвращает число изменённых строк.
- **`list_history_paginated(session, *, skip, limit) -> tuple[list[BroadcastHistoryRow], int]`** —
  страница журнала для `GET /deliveries?scope=history`. Делает `LEFT OUTER JOIN` с
  `Message` (по `message_primary_key`) и с `Chat` (по `max_chat_id = chat_id`),
  предзагружает вложения сообщения (`selectinload`), сортирует по `created_at` по
  убыванию (новые сверху) и возвращает список троек `(лог, сообщение?, чат?)` плюс
  общее количество. Внешнее (outer) соединение нужно, чтобы лог попадал в выдачу,
  даже если связанные сообщение или чат отсутствуют.

---

### `auth_user_cache_repository.py` — кэш пользователя в Redis

Файл [`auth_user_cache_repository.py`](./auth_user_cache_repository.py). Особый
«репозиторий»: он работает не с PostgreSQL, а с **Redis** и служит для ускорения
проверки авторизации (fast path в `AuthService.get_current_user`). Вместо запроса в
базу при каждом обращении сохраняется снимок данных пользователя в Redis на время,
сопоставимое с жизнью JWT.

- **`CachedUserRecord`** — неизменяемый датакласс-снимок `User` без связей
  (`primary_key`, `max_user_id`, `username`, `display_name`, `password_verified`,
  `password_verified_at`, `last_login_at`, `created_at`, `updated_at`).
- **`AuthUserCacheRepository(redis, *, ttl_seconds=300)`** — кэш. Ключ —
  `auth:user:{primary_key}`; TTL согласуется с окном JWT (задаётся в контейнере).
  - **`get_by_user_pk(user_primary_key) -> CachedUserRecord | None`** — читает
    снимок; при повреждённом JSON удаляет ключ и возвращает `None`.
  - **`set_from_user_fields(*, fields)`** — сохраняет снимок (плоский словарь) в
    Redis с TTL.
  - **`delete_by_user_pk(user_primary_key)`** — удаляет снимок (например, после
    обновления пользователя).
- **Вспомогательные функции:** `user_to_cache_fields(user)` (превращает ORM-объект
  `User` в плоский словарь для записи), `_record_from_dict`, `_parse_dt`,
  `_json_default` (сериализация/десериализация дат в ISO-формат).

Этот компонент намеренно не содержит бизнес-правил пароля и логики аутентификации —
только сериализация снимка для быстрого пути.

---

## Типовые операции (шпаргалка)

- `create` / `get_by_id` / `update` / `delete` — базовый CRUD;
- `create_many` — массовое создание;
- `find_many_by_conditions` — поиск по нескольким условиям (с поддержкой `IN`);
- `exists` — проверка существования;
- `get_by_id_with_relations` / `get_paginated` — выборки с предзагрузкой связей и
  пагинацией.

---

## Пример использования в сервисе

Метод `DeliveryService.schedule()` опирается на несколько репозиториев:

1. через `MessageRepository` проверяет, что сообщение существует;
2. через `ChatRepository` находит или создаёт нужные чаты;
3. через `DeliveryQueueRepository` создаёт записи очереди (по одной на пару
   «сообщение → чат»).

Фоновый диспетчер затем берёт «созревшие» записи методом
`DeliveryQueueRepository.claim_due_pending_for_dispatch` и отправляет их, фиксируя
итог в `BroadcastLog` через `BroadcastRepository`.

---

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../../документация/ПРАВИЛА_КОДА.md).

- Только SQL/ORM; без JWT, без Pydantic-DTO и без HTTP.
- Репозитории не делают `commit` — границами транзакции управляет `get_session`
  или вызывающий сервис; внутри допустимы `flush`/`refresh`.
- Сложные запросы (например, очередь доставки) оформляются одним методом
  репозитория с подробным docstring (упоминание `FOR UPDATE SKIP LOCKED` и т. п.).
- Для связей в асинхронном коде использовать «жадную» загрузку (`selectinload`),
  чтобы избежать ошибок ленивой подгрузки.
- `AuthUserCacheRepository` — только сериализация снимка пользователя для fast
  path, без бизнес-правил пароля и аутентификации.
