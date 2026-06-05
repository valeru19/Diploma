# Роутеры (HTTP-слой)

## Назначение каталога

Каталог `app/api/routers` содержит **роутеры** — модули, объявляющие URL-адреса
(эндпоинты) API и привязывающие к ним функции-обработчики. Роутер выполняет ровно три
задачи: принимает HTTP-запрос, проверяет входные данные через DTO (Pydantic-модель
запроса/ответа) и вызывает соответствующий **сервис** (класс с бизнес-логикой). Сам
роутер логики предметной области не содержит.

Ошибки роутеры не обрабатывают вручную: доменные исключения перехватываются глобально в
[`app/api/exception_handlers.py`](../exception_handlers.py) и превращаются в нужный HTTP-код.

### Общие технические детали всех роутеров

- **`route_class=DishkaRoute`** — все роутеры (кроме `health_router`) используют класс
  маршрута из библиотеки **Dishka** (DI-контейнер, внедрение зависимостей). Благодаря
  ему сервисы можно объявлять прямо в сигнатуре обработчика как `service: FromDishka[...]`,
  и контейнер сам создаст и передаст нужный объект на время запроса.
- **`@limiter.limit(...)`** — декоратор SlowAPI, ограничивающий частоту запросов по IP
  (см. [`rate_limiter.py`](../rate_limiter.py)). Лимиты берутся из настроек:
  `settings.api_rate_limit_read` — для операций чтения, `settings.api_rate_limit_write` —
  для операций записи, `settings.auth_password_ip_rate_limit` — для парольных ручек.
- **`request: Request`** — почти каждый обработчик принимает объект запроса. Он нужен
  декоратору SlowAPI для вычисления ключа клиента (IP); в теле обработчика часто стоит
  `_ = request`, что означает «параметр намеренно не используется напрямую».
- **DTO in/out** — у каждого обработчика тип входа и `response_model` (тип ответа) — это
  классы из [`dto/`](../dto/README.md).

## Маршрутизация (`registry.py` + `main.py`)

Файл `registry.py` — **агрегатор**: он импортирует все роутеры и собирает их в один
`api_router`, который и подключается в `main.py`. Структура такая:

- Напрямую (публично): `auth_router`, `health_router`.
- Через `protected_router` (с зависимостью `AUTH_REQUIRED`): `broadcast_router`,
  `delivery_router`, `chat_router`, `message_router`, `media_router`.

```7:30:max-backend/app/api/routers/registry.py
from fastapi import APIRouter

from app.api.routers.auth_router import router as auth_router
from app.api.routers.broadcast_router import router as broadcast_router
from app.api.routers.chat_router import router as chat_router
from app.api.routers.delivery_router import router as delivery_router
from app.api.routers.dependencies import AUTH_REQUIRED
from app.api.routers.health_router import router as health_router
from app.api.routers.media_router import router as media_router
from app.api.routers.message_router import router as message_router

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(health_router)

protected_router = APIRouter(dependencies=AUTH_REQUIRED)
protected_router.include_router(broadcast_router)
protected_router.include_router(delivery_router)
protected_router.include_router(chat_router)
protected_router.include_router(message_router)
protected_router.include_router(media_router)

api_router.include_router(protected_router)
```

| Группа | Защита |
|--------|--------|
| `auth_router` | Публично: `init`, `password`, `token`, `session-probe`. `me` и `logout` — с токеном (cookie/Bearer) |
| `health_router` | Без авторизации |
| `messages`, `chats`, `deliveries`, `media`, `broadcast` | `dependencies=AUTH_REQUIRED` → `get_current_user` |

Токен передаётся как HttpOnly cookie (для мини-приложения MAX) или как
`Authorization: Bearer` (для Swagger, после `POST /auth/max/token`).

### `dependencies.py` — общие зависимости роутеров

Модуль определяет две константы, которые подключают авторизацию:

- **`CURRENT_USER_DEPENDENCY = Depends(get_current_user)`** — используется в сигнатуре
  обработчика как `current_user: User = CURRENT_USER_DEPENDENCY`, когда обработчику нужен
  сам объект текущего пользователя (например, чтобы проверить автора при удалении).
- **`AUTH_REQUIRED = [Depends(get_current_user)]`** — список зависимостей для декоратора
  `@router.*(..., dependencies=AUTH_REQUIRED)` или для целой группы (`protected_router`).
  Здесь объект пользователя не передаётся в обработчик, но доступ без токена запрещён.

Обе ссылаются на `get_current_user` из [`dependencies/auth.py`](../dependencies/auth.py).

## `auth_router.py` (тег Authentication, префикс `/auth/max`)

Поток входа: проверка `initData` (подписанные данные, которые MAX передаёт
мини-приложению) → при необходимости пароль деканата → выпуск JWT (в cookie и/или в
теле ответа). Помимо обработчиков, в файле есть два вспомогательных приёма:
`_apply_session_cookie` ставит HttpOnly-cookie с токеном, а `_with_access_token`
дублирует JWT в теле ответа (страховка для desktop MAX, где cookie в iframe может не
сохраниться).

| Метод | Путь | Назначение | Защита |
|-------|------|------------|--------|
| POST | `/auth/max/token` | **Login** для Swagger/API-клиентов: проверяет `initData` + пароль, возвращает `access_token` (Bearer) в теле и параллельно ставит cookie. `operation_id=auth_login_token`. Лимит `auth_password_ip_rate_limit` | Публично |
| POST | `/auth/max/init` | Первый шаг входа: проверка `initData`. Если пользователь уже проходил пароль — ставится cookie с JWT (и токен дублируется в теле); иначе ответ `password_required=true` | Публично |
| POST | `/auth/max/password` | Проверка пароля деканата: cookie-сессия + `PasswordAttemptGuard` по `max_user_id`. Лимит `auth_password_ip_rate_limit` | Публично |
| GET | `/auth/max/me` | Текущая сессия: данные пользователя из `get_current_user` (`CURRENT_USER_DEPENDENCY`) | Токен (cookie/Bearer) |
| POST | `/auth/max/logout` | Отзыв JWT (заносит `jti` в denylist), сброс `password_verified`, удаление cookie. Возвращает 204. Токен берётся из Bearer или cookie через `_extract_access_token` | Токен (опционально) |
| GET | `/auth/max/session-probe` | Диагностика cookie/заголовков. Работает только при `AUTH_SESSION_PROBE_ENABLED=true`, иначе бросает `SessionProbeDisabledException` (→ 404) | Публично (под флагом) |

Пояснения к полям:
- **`jti`** — уникальный идентификатор токена; занесение `jti` в denylist (список
  отозванных) делает токен недействительным до истечения срока.
- **пароль деканата** — общий пароль доступа к мини-приложению (хранится в настройках в
  виде SHA-256, не в открытом виде).

## `message_router.py` (тег messages, префикс `/messages`)

Каталог контента рассылки: текст и/или вложения (`media_asset_ids`). Защита — через
`protected_router`. У удаления и его POST-алиаса дополнительно запрашивается
`current_user`, чтобы проверить право «автор или администратор».

| Метод | Путь | Назначение | Код успеха |
|-------|------|------------|-----------|
| POST | `/messages` | Создать `Message` (текст и/или `media_asset_ids`). Запись | 201 |
| GET | `/messages` | Список каталога сообщений (с метаданными вложений). Чтение | 200 |
| GET | `/messages/{message_primary_key}` | Одно сообщение по внутреннему ID. Чтение | 200 |
| PATCH | `/messages/{message_primary_key}` | Частичное обновление текста/вложений. Запись | 200 |
| DELETE | `/messages/{message_primary_key}` | Удалить (только автор или admin; передаётся `current_user`). Запись | 204 |
| POST | `/messages/{message_primary_key}/update` | POST-алиас `PATCH` (см. ниже) | 200 |
| POST | `/messages/{message_primary_key}/delete` | POST-алиас `DELETE` (см. ниже) | 204 |

## `chat_router.py` (тег chats, префикс `/chats`)

Локальный каталог чатов в нашей БД и синхронизация со списком бесед MAX. Защита —
через `protected_router`.

| Метод | Путь | Назначение | Код успеха |
|-------|------|------------|-----------|
| POST | `/chats` | Создать локальную запись `Chat` с внешним `max_chat_id`. Запись | 201 |
| GET | `/chats` | Локальный каталог чатов (цели доставки). Чтение | 200 |
| GET | `/chats/from-max-platform` | Беседы MAX, где состоит бот, с отметкой «уже в каталоге». Чтение | 200 |
| GET | `/chats/{chat_primary_key}` | Один `Chat` по внутреннему ID. Чтение | 200 |
| PATCH | `/chats/{chat_primary_key}` | Обновить `title`/`is_active` (при `is_active=false` worker не отправляет в чат). Запись | 200 |
| DELETE | `/chats/{chat_primary_key}` | Вывести бота из беседы в MAX и удалить запись `Chat` вместе с её очередью. Запись | 204 |
| POST | `/chats/{chat_primary_key}/update` | POST-алиас `PATCH` | 200 |
| POST | `/chats/{chat_primary_key}/delete` | POST-алиас `DELETE` | 204 |

Каталог наполняется автоматически: Celery beat-задача `sync_bot_chats_into_catalog`
периодически (`CHAT_CATALOG_SYNC_INTERVAL_SEC`) добавляет беседы, в которые добавлен бот
(только добавление). Удаление чата выводит бота из беседы, поэтому до ручного повторного
добавления бота синхронизация её обратно не вернёт.

### Про POST-алиасы (важная деталь развёртывания)

Некоторые reverse-proxy (обратные прокси перед приложением) режут методы `PATCH` и
`DELETE`, отвечая `405 Method Not Allowed`. Чтобы мини-приложение работало в таких
условиях, для чатов и сообщений добавлены **POST-алиасы**: `…/update` дублирует `PATCH`,
а `…/delete` дублирует `DELETE`. Они вызывают те же методы сервиса.

## `delivery_router.py` (тег deliveries, префикс `/deliveries`)

Очередь доставки: постановка немедленно/по расписанию, отмена, статус и постраничные
списки. Защита — через `protected_router`.

| Метод | Путь | Назначение |
|-------|------|------------|
| POST | `/deliveries/send-now` | Поставить сообщение в очередь на немедленную отправку (тело — `DeliveryCreateRequestDTO`) |
| POST | `/deliveries/schedule` | Запланировать отправку на будущее (`scheduled_at`) |
| POST | `/deliveries/{queue_item_primary_key}/cancel` | Отменить элемент очереди (если отправка ещё не завершена) |
| GET | `/deliveries/{queue_item_primary_key}` | Статус одного элемента очереди |
| GET | `/deliveries` | Постраничный список. Параметры: `skip` (≥0), `limit` (1..100), `scope` |

Параметр `scope` (тип `Literal["queue", "history"]`, по умолчанию `queue`):
- `queue` — активная очередь (ближайшая отправка сверху);
- `history` — журнал фактических попыток из `broadcast_logs` (успешные и неудачные).

Путевой параметр `queue_item_primary_key` объявлен как `Path(gt=0)` — должен быть
положительным целым (внутренний ключ строки очереди).

## `media_router.py` (тег media, префикс `/media`)

Загрузка медиафайла в локальное хранилище для последующей привязки к сообщению. Защита —
через `protected_router`.

| Метод | Путь | Назначение | Код успеха |
|-------|------|------------|-----------|
| POST | `/media/upload` | Загрузить файл (`multipart/form-data`, поле `file`) → вернуть `MediaAssetDTO` с `media_asset_id`/`primary_key` для `Message` | 201 |

Файл принимается как `UploadFile` (потоковый объект FastAPI). Дальше валидацию MIME/размера
и сохранение на диск выполняет `MediaService.upload`.

## `broadcast_router.py` (тег broadcast, префикс `/broadcast`)

Ручной запуск стартовой рассылки. Защита — через `protected_router`.

| Метод | Путь | Назначение |
|-------|------|------------|
| POST | `/broadcast/startup` | Ручной запуск стартовой рассылки по всем беседам MAX, где есть бот; возвращает `BroadcastResultDTO` (`sent`/`failed`). Текст фиксирован: «Ручной запуск рассылки.» |

## `health_router.py` (тег health, без префикса)

Health-check для Docker и балансировщика. **Без авторизации** и без `DishkaRoute`. Это
единственный роутер, где допустим `try/except` — он нужен, чтобы проверить доступность
зависимостей и при сбое вернуть 503, не «роняя» процесс.

| Метод | Путь | Назначение |
|-------|------|------------|
| GET | `/health` | Liveness: процесс жив (БД/Redis не проверяются), всегда `{"status": "ok"}` |
| GET | `/health/ready` | Readiness: проверка PostgreSQL (`SELECT 1`) и Redis (`ping`). При сбое любой зависимости — HTTP 503 и `{"status": "degraded", "checks": {...}}` |

- **Liveness** — «жив ли процесс» (можно ли вообще достучаться).
- **Readiness** — «готов ли принимать трафик» (доступны ли база и кэш). Оркестратор
  (например, Docker/Kubernetes) по 503 перестаёт направлять трафик на этот экземпляр.

Подробная сверка требований авторизации: [`docs/AUTH_REQUIREMENTS.md`](../../../docs/AUTH_REQUIREMENTS.md).

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../../../документация/ПРАВИЛА_КОДА.md).

- Новые защищённые роуты — только через `protected_router` в `registry.py` с `AUTH_REQUIRED`.
- В файле роутера: `DishkaRoute`, `FromDishka`, DTO in/out; **без** `HTTPException` и без
  `try/except` для доменных ошибок (исключение — `health_router`).
- Текущий пользователь: `CURRENT_USER_DEPENDENCY` (когда нужен объект `User`) или неявно
  через `AUTH_REQUIRED` на роутере/группе.
- Публичные auth-ручки — в `auth_router`; Swagger login — `POST /auth/max/token`.
- На каждом обработчике — docstring; параметр `request: Request` нужен SlowAPI.
- Таблицы маршрутов в этом README обновлять при добавлении/изменении эндпоинтов.
