# MAX Broadcast Bot — серверная часть (backend)

Это серверная часть («бэкенд», англ. *backend* — невидимая пользователю часть программы, которая хранит
данные и выполняет бизнес-логику) приложения **MAX Broadcast Bot** — бота-рассыльщика для мессенджера **MAX**.
Бот предназначен для деканата ПНИПУ: сотрудники готовят объявления и через мини-приложение (англ. *mini app* —
небольшое веб-приложение, встроенное прямо в мессенджер) рассылают их в нужные беседы MAX — сразу или по
расписанию.

Документ описывает бэкенд целиком: как он устроен, как его запустить, какие у него интерфейсы (англ. *API* —
«программный интерфейс», набор HTTP-адресов, через которые с сервером общаются другие программы), как работает
очередь отправки и фоновый обработчик, как устроены безопасность и ограничения нагрузки, какие есть настройки,
как применять миграции базы данных и запускать тесты.

> Если вы видите проект впервые, читайте сверху вниз: каждый новый термин поясняется при первом появлении.
> Карта внутренних слоёв кода (что лежит в каждой папке) описана отдельно — см. [`app/README.md`](app/README.md).

---

## 1. Что умеет бот

- **Немедленная отправка** — поставить заранее подготовленное сообщение в очередь и отправить «прямо сейчас».
- **Отложенная отправка** — запланировать отправку на конкретную дату и время в будущем.
- **Очередь доставки и фоновый воркер** — отправка выполняется не в момент HTTP-запроса, а отдельным фоновым
  процессом (англ. *worker* — «рабочий процесс», который выполняет задачи в фоне), поэтому пользователь не ждёт,
  пока сообщение дойдёт до всех бесед.
- **Рассылка с вложениями** — текст и/или файлы (фото, видео, аудио, документы), с учётом ограничений MAX на
  количество вложений в одном сообщении.
- **Каталог бесед** — локальный список бесед MAX, в которые добавлен бот; пополняется автоматически.
- **Авторизация мини-приложения** — вход по подписи MAX `initData` плюс одноразовый пароль деканата, после чего
  выдаётся токен сессии (JWT, см. ниже).
- **Реакция на команду `/start`** — опциональный приём входящих событий MAX (*long polling*).

### Доменные сущности (основные «объекты» предметной области)

| Сущность | Что описывает |
|----------|---------------|
| `User` | Пользователь (сотрудник деканата), который создаёт сообщения и инициирует рассылки. |
| `Chat` | Беседа MAX, куда бот может писать. Хранит внешний идентификатор `max_chat_id` и локальный `title`, `is_active`. |
| `Message` | Заготовка рассылки: текст и/или несколько вложений (поля `media_asset_ids` / связи `message_media_links`). |
| `MediaAsset` | Метаданные одного загруженного файла в локальном хранилище `storage/uploads/`. |
| `MessageMediaLink` | Связь «сообщение ↔ вложение» с порядком следования (`sort_order`). |
| `DeliveryQueue` | Задача доставки одного `Message` в один `Chat`: `scheduled_at`, `delivered_at`, `status`, `attempts`, `last_error`. |
| `BroadcastLog` | Журнал фактических попыток отправки (что, куда, успех/ошибка, источник). |

Подробное описание каждой сущности, её полей и связей — в [`app/models/README.md`](app/models/README.md).

---

## 2. Технологический стек

Бэкенд написан на **Python 3.11+** и собирается менеджером зависимостей **Poetry** (см. [`pyproject.toml`](pyproject.toml)).
Ключевые библиотеки:

| Технология | Роль в проекте |
|------------|----------------|
| **FastAPI** | Веб-фреймворк, на котором построено HTTP API (обработка запросов, валидация, автодокументация Swagger). |
| **Dishka** | Контейнер внедрения зависимостей (англ. *Dependency Injection* — приём, при котором объекты получают свои зависимости «извне», а не создают их сами). |
| **SQLAlchemy 2.0** (+ **asyncpg**) | ORM (*Object-Relational Mapping* — отображение строк таблиц БД на объекты Python) и асинхронный драйвер PostgreSQL. |
| **Alembic** | Версионируемые миграции схемы базы данных (управляемое изменение структуры таблиц). |
| **PostgreSQL** | Реляционная база данных: хранит пользователей, беседы, сообщения, очередь доставки и журнал. |
| **Redis** | Быстрое хранилище «ключ-значение» в памяти; здесь — брокер задач Celery, хранилище лимитов, denylist токенов, кэш. |
| **Celery** (`worker` + `beat`) | Система фоновых задач: `worker` исполняет задачи, `beat` периодически ставит их по расписанию. |
| **slowapi** | Ограничение частоты HTTP-запросов по IP-адресу (*rate limiting*). |
| **PyJWT** | Выпуск и проверка токенов сессии JWT (стандартная библиотека, не самописная криптография). |
| **httpx** | Асинхронный HTTP-клиент для вызовов внешнего MAX Platform API. |
| **structlog** | Структурированное логирование (записи в виде «событие + поля», удобно для машинного анализа). |
| **uvicorn** | ASGI-сервер, на котором запускается FastAPI-приложение. |

---

## 3. Архитектура: как устроен бэкенд

Код разделён на **слои** — независимые уровни ответственности. Запрос проходит их строго сверху вниз, что
упрощает чтение, тестирование и изменение кода:

```
HTTP-запрос
   │
   ▼
router (app/api/routers)      — принимает запрос, проверяет формат, ничего не вычисляет сам
   │
   ▼
service (app/api/services)    — бизнес-логика (правила предметной области)
   │
   ▼
repository (app/repositories) — доступ к данным (SQL-запросы через ORM)
   │
   ▼
PostgreSQL / Redis / MAX API
```

Правило слоёв: **router → service → repository**. Слой `api` не обращается к базе данных напрямую; фоновые
процессы (`worker`, `bot`) работают через сервисы и репозитории. Доменные ошибки не «ловятся» в роутерах, а
превращаются в HTTP-ответы централизованно — в [`app/api/exception_handlers.py`](app/api/exception_handlers.py).

Точка входа приложения — [`app/main.py`](app/main.py). При старте она:
1. создаёт DI-контейнер (`create_container`) — «сборочный цех», который знает, как построить любой сервис;
2. создаёт объект `FastAPI` с `lifespan`-хуком (код, выполняемый при запуске и остановке приложения);
3. подключает CORS (правила, какие сайты-источники мини-приложения могут обращаться к API);
4. настраивает rate limiter (SlowAPI), DI (Dishka), обработчики исключений и схему безопасности OpenAPI;
5. подключает единый агрегатор маршрутов `api_router` из [`app/api/routers/registry.py`](app/api/routers/registry.py).

Развёрнутая «карта» каждой папки и сквозной поток данных — в [`app/README.md`](app/README.md).

---

## 4. HTTP API

Адрес API по умолчанию — `http://localhost:8000`. Интерактивная документация доступна по `/docs` (Swagger UI) —
там можно вызвать любой эндпоинт прямо из браузера. Все маршруты, **кроме** `/auth/max/*` и `/health*`, требуют
действительный токен сессии (см. раздел «Безопасность»).

### 4.1. Авторизация (`/auth/max/*`) — публичные маршруты

Эти эндпоинты не требуют токена на уровне роутера, потому что именно через них токен и выдаётся.

| Метод и путь | Назначение |
|--------------|------------|
| `POST /auth/max/init` | Первый шаг входа: проверка подписи `initData` мини-приложения MAX. Если пользователь ещё не подтверждал пароль — ответ `password_required: true`; иначе сразу выдаётся токен. |
| `POST /auth/max/password` | Подтверждение пароля деканата и выдача токена. Защищён многоуровневым контролем перебора (см. ниже). |
| `POST /auth/max/token` | Логин для Swagger и API-клиентов: возвращает `access_token` в теле ответа (стиль OAuth2), чтобы вставить его в кнопку Authorize. |
| `POST /auth/max/logout` | Завершение сессии: текущий токен заносится в denylist Redis, флаг `password_verified` сбрасывается, cookie удаляется. |
| `GET /auth/max/me` | Данные текущей сессии (требует валидный токен). |
| `GET /auth/max/session-probe` | Диагностика cookie; включается только флагом `AUTH_SESSION_PROBE_ENABLED=true`, в проде отключена. |

Токен принимается двумя способами: в **HttpOnly cookie** (cookie, недоступная JavaScript-коду в браузере, — так
безопаснее, используется мини-приложением) с именем из `AUTH_COOKIE_NAME`, либо в заголовке
`Authorization: Bearer <access_token>` (используется Swagger и внешними клиентами). Подробности — в
[`docs/AUTH_REQUIREMENTS.md`](docs/AUTH_REQUIREMENTS.md).

### 4.2. Медиа (`/media`)

| Метод и путь | Назначение |
|--------------|------------|
| `POST /media/upload` | Загрузка одного файла. Проверяются расширение, «магические байты» (сигнатура содержимого) и лимит размера. Возвращается `media_asset_id`, который затем кладётся в `Message.media_asset_ids[]`. |

Фоновую часть доставки медиа (группировка вложений под лимиты MAX, повторные попытки при `attachment.not.ready`)
выполняет [`app/bot/media_delivery.py`](app/bot/media_delivery.py). Правила и лимиты — в
[`документация/МЕДИА_И_STORAGE.md`](../документация/МЕДИА_И_STORAGE.md).

### 4.3. Сообщения (`/messages`) и беседы (`/chats`) — CRUD

CRUD — это четыре базовые операции над данными: *Create / Read / Update / Delete* (создать / прочитать /
изменить / удалить).

| Метод и путь | Назначение |
|--------------|------------|
| `GET \| POST /messages`, `GET \| PATCH \| DELETE /messages/{id}` | Каталог заготовок рассылки (текст и/или `media_asset_ids[]`). `DELETE` разрешён только автору сообщения или администратору. |
| `POST /messages/{id}/update`, `POST /messages/{id}/delete` | POST-алиасы для `PATCH`/`DELETE`: некоторые обратные прокси режут методы `PATCH`/`DELETE` (ошибка 405), поэтому мини-приложение использует эти запасные пути. |
| `GET \| POST /chats`, `GET \| PATCH \| DELETE /chats/{id}` | Локальный каталог бесед (`max_chat_id`, `title`, `is_active`). |
| `GET /chats/from-max-platform` | Список бесед MAX, где состоит бот, с отметкой, есть ли беседа в локальном каталоге. |
| `POST /chats/{id}/update`, `POST /chats/{id}/delete` | POST-алиасы для `PATCH`/`DELETE`. Удаление беседы выводит бота из неё в MAX. |

### 4.4. Очередь доставки (`/deliveries`)

| Метод и путь | Назначение |
|--------------|------------|
| `POST /deliveries/send-now` | Поставить сообщение в очередь на отправку «сейчас». В теле — `message_primary_key` и `chat_ids` (**внешние** `max_chat_id` MAX). |
| `POST /deliveries/schedule` | Отложенная отправка; поле `scheduled_at` обязательно и должно быть в будущем. |
| `POST /deliveries/{queue_item_primary_key}/cancel` | Отмена задачи доставки, если отправка ещё не завершена. |
| `GET /deliveries/{queue_item_primary_key}` | Статус одной задачи доставки. |
| `GET /deliveries?skip=&limit=&scope=` | Постраничный список. `scope=queue` — активная очередь; `scope=history` — журнал из `broadcast_logs`. Ответ: `{ "items": [...], "total": N }`, `limit` по умолчанию 100. |

За один запрос можно адресовать не более `DELIVERY_MAX_CHAT_IDS_PER_REQUEST` (по умолчанию 100) бесед; все
`max_chat_id` должны присутствовать в каталоге и быть включёнными (`is_active=true`).

### 4.5. Прочее

| Метод и путь | Назначение |
|--------------|------------|
| `POST /broadcast/startup` | Ручной запуск «стартовой рассылки» по всем беседам, известным MAX API. Возвращает счётчики `sent`/`failed`. |
| `GET /health` | *Liveness* — проверка «процесс жив» (без обращения к БД/Redis). |
| `GET /health/ready` | *Readiness* — проверка готовности: доступны PostgreSQL и Redis. При сбое — HTTP 503, чтобы оркестратор не направлял трафик на неготовый экземпляр. |

---

## 5. Очередь доставки и фоновый воркер

Очередь доставки — это **реляционная очередь**: задачи хранятся не в Redis, а строками в таблице
`delivery_queues` PostgreSQL. Celery лишь исполняет уже захваченные из БД задачи. Такой подход даёт надёжность
(задача переживёт перезапуск) и прозрачность (статус виден в SQL).

**Жизненный цикл одной задачи** (поле `status`):

```
pending → queued → processing → sent | failed
                         ↘ retrying → (повтор Celery) → sent | failed
```

**Как это работает по шагам:**

1. **Beat (планировщик)** каждые `CELERY_QUEUE_POLL_INTERVAL_SEC` секунд запускает задачу
   `dispatch_due_delivery_queue_items` (диспетчер).
2. **Диспетчер** атомарно (за одну транзакцию) забирает «созревшие» записи (`scheduled_at` уже наступило) с
   помощью SQL-конструкции `SELECT … FOR UPDATE SKIP LOCKED`: строки блокируются только текущим сеансом, а уже
   занятые другим процессом пропускаются без ожидания. Захваченные строки переводятся `pending → queued`, затем
   следует `commit`. Реализация — `DeliveryQueueRepository.claim_due_pending_for_dispatch`.
3. После `commit` для каждого захваченного `primary_key` ставится отдельная задача `send_delivery_queue_item`.
4. **Воркер** загружает вложения в MAX, группирует их под лимиты платформы, отправляет текст и медиа через MAX
   API, затем обновляет статус (`sent` / `failed`, либо `retrying` при временной ошибке) и пишет `BroadcastLog`.
5. **Повторы** (*retry*) при временных ошибках (сетевые сбои, `429`, `5xx`, `attachment.not.ready`) выполняются с
   экспоненциальной задержкой и случайным разбросом (*jitter*); число попыток ограничено `DELIVERY_MAX_RETRIES`.

Благодаря `SKIP LOCKED` несколько экземпляров `beat`/`worker` **не дублируют** отправку: занятые строки
пропускаются, а уже переведённые в `queued` не попадают в новую выборку `pending`.

Кроме диспетчера, `beat` периодически запускает `sync_bot_chats_into_catalog` (каждые
`CHAT_CATALOG_SYNC_INTERVAL_SEC` секунд): беседы, в которые добавлен бот, автоматически появляются в каталоге
(режим «только добавление» — записи не удаляются, чтобы частичные ответы MAX API не вычищали каталог).

Подробности:
- [`документация/ОЧЕРЕДЬ_ДОСТАВКИ_FOR_UPDATE_SKIP_LOCKED.md`](../документация/ОЧЕРЕДЬ_ДОСТАВКИ_FOR_UPDATE_SKIP_LOCKED.md) — атомарный захват;
- [`документация/RETRY_ОЧЕРЕДИ_ДОСТАВКИ.md`](../документация/RETRY_ОЧЕРЕДИ_ДОСТАВКИ.md) — стратегия повторов.

Ключевые файлы:
- [`app/repositories/delivery_queue_repository.py`](app/repositories/delivery_queue_repository.py) — захват очереди;
- [`app/worker/celery_app.py`](app/worker/celery_app.py) — конфигурация Celery и расписание `beat`;
- [`app/worker/tasks.py`](app/worker/tasks.py) — сами задачи диспетчера, отправки и синхронизации каталога.

---

## 6. Безопасность и ограничения

### 6.1. Поток входа (аутентификация)

Аутентификация — подтверждение «кто вы». В мини-приложении она двухступенчатая:

1. **Подпись `initData`** ([`app/core/security.py`](app/core/security.py)). MAX передаёт мини-приложению строку
   `initData` с данными пользователя и криптографической подписью HMAC-SHA256. Сервер пересчитывает подпись
   секретом, производным от токена бота, и сравнивает побайтово — так подтверждается, что данные действительно от
   MAX и не подделаны. Дополнительно проверяется «свежесть» (`auth_date` не старше `AUTH_MAX_INIT_DATA_TTL_SECONDS`).
2. **Пароль деканата** — общий одноразовый ключ доступа. В конфигурации хранится **только** его SHA-256-хэш
   (`DEAN_ACCESS_PASSWORD_SHA256`), сам пароль на сервере не хранится; сравнение — в постоянном времени
   (`hmac.compare_digest`), что защищает от атак по времени ответа.

После успешного входа пользователю присваивается флаг `password_verified=true` и выдаётся токен сессии.

### 6.2. JWT — токены сессии ([`app/core/jwt_token_service.py`](app/core/jwt_token_service.py))

JWT (*JSON Web Token*) — это подписанный сервером «пропуск», который клиент предъявляет при каждом запросе.
Выпуск и проверка выполняются библиотекой **PyJWT** (алгоритм HS256). Токен содержит поля (*claims*): `sub`
(идентификатор пользователя), `max_user_id`, `iat` (время выпуска), `nbf` (не раньше), `exp` (срок годности),
`iss` (издатель), `aud` (получатель) и `jti` (уникальный идентификатор токена, UUID). При проверке
контролируются подпись, `exp`, `iat`, `nbf`, `iss`, `aud`. Параметр `JWT_LEEWAY_SECONDS` задаёт допуск на
рассинхрон часов между серверами (без него токен «из будущего» был бы отклонён).

### 6.3. Отзыв токенов ([`app/core/token_revocation_store.py`](app/core/token_revocation_store.py))

JWT нельзя «удалить» с клиента, поэтому для выхода из системы применяется **denylist** (список запрещённых) в
Redis: при logout `jti` записывается ключом `jwt:revoked:{jti}` со сроком жизни, равным остатку жизни токена. При
каждом защищённом запросе после декодирования токена проверяется, не отозван ли его `jti`. Сборкой текущего
пользователя занимается `AuthService.get_current_user`: сначала «быстрый путь» через кэш в Redis, при промахе —
запрос в PostgreSQL с последующим обновлением кэша.

### 6.4. Защита от перебора пароля ([`app/core/password_attempt_guard.py`](app/core/password_attempt_guard.py))

Цель перебора идентифицируется как SHA-256 от `max_user_id` (вычисляется после проверки `initData`). Статус
пользователя в БД при этом **не меняется** — то есть невозможно «заблокировать» чужой аккаунт извне (защита от
DoS по логинам). Все счётчики живут в Redis:

| Механизм | Переменные конфигурации |
|----------|-------------------------|
| Счётчик ошибок в скользящем окне | `AUTH_PASSWORD_FAILURE_WINDOW_SECONDS` |
| Экспоненциальная задержка между попытками (*backoff*) | `AUTH_PASSWORD_BACKOFF_SECONDS` (например, `1,5,30,300`) |
| Блокировка (*lockout*) после N ошибок | `AUTH_PASSWORD_MAX_ATTEMPTS`, `AUTH_PASSWORD_LOCKOUT_SECONDS` |
| Дополнительный лимит по IP (SlowAPI) | `AUTH_PASSWORD_IP_RATE_LIMIT` |

При блокировке возвращается HTTP **429** с заголовком `Retry-After`. После успешного входа все счётчики
сбрасываются.

### 6.5. Ограничение частоты запросов — SlowAPI ([`app/api/rate_limiter.py`](app/api/rate_limiter.py))

*Rate limiting* срезает чрезмерную нагрузку. Стратегия — «фиксированное окно» (*fixed window*), хранилище —
Redis, ключ — IP-адрес клиента.

- `API_RATE_LIMIT_READ` (по умолчанию `120/minute`) — для запросов чтения (`GET`).
- `API_RATE_LIMIT_WRITE` (по умолчанию `30/minute`) — для запросов записи (`POST`/`PATCH`/`DELETE`).
- Дополнительно на `POST /auth/max/password` — `AUTH_PASSWORD_IP_RATE_LIMIT`.

### 6.6. Cookie сессии ([`app/core/auth_cookies.py`](app/core/auth_cookies.py))

Мини-приложение хранит токен в HttpOnly cookie (а не в `localStorage`), что снижает риск кражи токена через
XSS. Атрибуты `Secure` и `SameSite=None` автоматически проставляются при работе по HTTPS или в iframe desktop-MAX,
а также управляются переменными `AUTH_COOKIE_SECURE`, `AUTH_COOKIE_SAMESITE`, `AUTH_COOKIE_PATH`.

Полная сверка требований по авторизации — [`docs/AUTH_REQUIREMENTS.md`](docs/AUTH_REQUIREMENTS.md).

---

## 7. Long Polling (приём входящих событий MAX)

*Long polling* («долгий опрос») — способ получать входящие события: сервер держит HTTP-запрос открытым, пока не
появится событие. Только так (или через webhook) бот узнаёт о команде `/start` и о запуске бота пользователем
(`bot_started`) и может ответить справкой. Без long polling бот умеет только рассылать (исходящие вызовы), но не
реагировать на входящие.

- Включается флагом `MAX_LONG_POLLING_ENABLED=true`.
- В MAX long polling и webhook взаимоисключающи; должен работать **ровно один** экземпляр поллера.
- Реализация — [`app/bot/long_polling.py`](app/bot/long_polling.py); запускается в `lifespan` приложения.
- Текст справки переопределяется переменной окружения `BOT_HELP_TEXT`.

---

## 8. Конфигурация

Все переменные среды (*environment variables* — настройки, передаваемые приложению извне, чтобы не «зашивать» их
в код) с пояснениями и примерами значений собраны в [`.env.example`](.env.example). Их читает класс `Settings`
([`app/core/config.py`](app/core/config.py)) на базе **pydantic-settings**: значения берутся из файла `.env` и из
системного окружения, при этом строковые поля автоматически приводятся к нужным типам.

Логические группы переменных:

- **MAX (внешняя платформа)** — `MAX_TOKEN`, `MAX_API_BASE_URL`, `MAX_REQUEST_TIMEOUT`, `MAX_BROADCAST_RPS`,
  `MAX_LONG_POLLING_ENABLED`, `BOT_HELP_TEXT`.
- **API и Celery** — `API_RATE_LIMIT_READ`, `API_RATE_LIMIT_WRITE`, `CELERY_QUEUE_POLL_INTERVAL_SEC`,
  `CELERY_DISPATCH_BATCH_SIZE`, `CHAT_CATALOG_SYNC_INTERVAL_SEC`, `STARTUP_BROADCAST_TEXT`,
  `STARTUP_BROADCAST_ENABLED`, `CORS_ALLOW_ORIGINS`, `AUTH_SESSION_PROBE_ENABLED`.
- **Инфраструктура** — `REDIS_URL`, `DATABASE_URL`, `LOG_LEVEL`.
- **Авторизация** — `AUTH_MAX_INIT_DATA_TTL_SECONDS`, `DEAN_ACCESS_PASSWORD_SHA256`, `AUTH_ADMIN_MAX_USER_IDS`.
- **JWT** — `JWT_SECRET`, `JWT_ACCESS_TOKEN_TTL_MINUTES`, `JWT_ISSUER`, `JWT_AUDIENCE`, `JWT_LEEWAY_SECONDS`.
- **Пароль деканата (Redis)** — `AUTH_PASSWORD_MAX_ATTEMPTS`, `AUTH_PASSWORD_LOCKOUT_SECONDS`,
  `AUTH_PASSWORD_FAILURE_WINDOW_SECONDS`, `AUTH_PASSWORD_BACKOFF_SECONDS`, `AUTH_PASSWORD_IP_RATE_LIMIT`.
- **Cookie** — `AUTH_COOKIE_NAME`, `AUTH_COOKIE_SECURE`, `AUTH_COOKIE_SAMESITE`, `AUTH_COOKIE_PATH`.
- **Доставка** — `DELIVERY_SCHEDULE_MIN_FUTURE_SECONDS`, `DELIVERY_MAX_CHAT_IDS_PER_REQUEST`,
  `DELIVERY_MAX_RETRIES`, `DELIVERY_RETRY_BACKOFF_MAX_SECONDS`, `DELIVERY_MULTI_MESSAGE_GAP_SECONDS`.
- **Медиа и вложения** — `MEDIA_UPLOAD_ROOT`, `MEDIA_UPLOAD_CHUNK_SIZE`, `MEDIA_IMAGE_MAX_BYTES`,
  `MEDIA_VIDEO_MAX_BYTES`, `MEDIA_AUDIO_MAX_BYTES`, `MEDIA_FILE_MAX_BYTES`, `MEDIA_MAX_UPLOAD_TIMEOUT_SECONDS`,
  `MEDIA_MAX_ATTACHMENT_TOKEN_CACHE_TTL`, `DELIVERY_ATTACHMENT_POST_UPLOAD_DELAY_*`,
  `DELIVERY_ATTACHMENT_SEND_RETRY_DELAYS`, `DELIVERY_ATTACHMENT_NOT_READY_RETRY_MIN_SECONDS`.

> Часть значений (`max_token`, `dean_access_password_sha256`, `jwt_secret`) обязательны: без них приложение не
> стартует. Их следует хранить в секретах, а не в системе контроля версий.

---

## 9. Хранилище данных и модели

Все ORM-модели наследуются от общего базового класса `Base` ([`app/core/base.py`](app/core/base.py)), который
автоматически:
- строит имя таблицы из имени класса (`BroadcastLog` → `broadcast_logs`);
- добавляет единый первичный ключ `primary_key`;
- добавляет временны́е метки `created_at` и `updated_at`, проставляемые самой БД (чтобы время было согласованным
  при одновременной записи из нескольких процессов).

Подключение к PostgreSQL централизовано в `DatabaseHelper` ([`app/core/db_helper.py`](app/core/db_helper.py)):
он хранит асинхронный «движок» (*engine*) и фабрику сессий с `pool_pre_ping=True` (проверка живости соединения
перед выдачей из пула). Внутри HTTP-запроса сессия выдаётся через DI и автоматически делает `commit` при успехе
или `rollback` при ошибке ([`app/core/database.py`](app/core/database.py)).

Загруженные файлы лежат в `storage/uploads/ГГГГ/ММ/ДД/{uuid}.{ext}`
([`app/storage/local_media_storage.py`](app/storage/local_media_storage.py)); в БД хранится только относительный
путь и метаданные. Том `storage/uploads` смонтирован и в `bot-app`, и в `bot-worker`, чтобы воркер читал файлы при
доставке.

---

## 10. Миграции базы данных

Миграция — управляемое, версионируемое изменение структуры БД. Источник схемы — ORM-модели в `app/models/*`;
сравнение моделей с текущей схемой и генерацию миграций выполняет **Alembic** ([`alembic/env.py`](alembic/env.py),
настройки `compare_type` и `compare_server_default` включены для корректного автогенерирования).

**Перед первым запуском** примените все миграции:

```powershell
poetry run alembic upgrade head
```

**Создание новой миграции** после изменения моделей:

```powershell
poetry run alembic revision --autogenerate -m "describe_change"
```

Рекомендуемый цикл изменения схемы:

1. Изменить ORM-модели в `app/models/*`.
2. Сгенерировать миграцию командой `--autogenerate`.
3. Проверить и при необходимости поправить файл в `alembic/versions/*`.
4. Применить: `poetry run alembic upgrade head`.

В Docker Compose миграции применяет отдельный сервис `migrate` ещё до старта приложения и воркера.

---

## 11. Запуск

### 11.1. Через Docker Compose (рекомендуется)

1. Скопируйте `.env.example` в `.env` и заполните переменные (как минимум `MAX_TOKEN`, `DEAN_ACCESS_PASSWORD_SHA256`,
   `JWT_SECRET`).
2. Поднимите контейнеры из каталога `max-backend`:

```powershell
docker compose up --build
```

Файл [`docker-compose.yml`](docker-compose.yml) поднимает следующие сервисы:

| Сервис | Роль |
|--------|------|
| `migrate` | Одноразово применяет миграции (`alembic upgrade head`) и завершается; остальные сервисы ждут его успеха. |
| `bot-app` | FastAPI API (порт `8000`); содержит healthcheck по `/health/ready`. |
| `bot-worker` | Celery worker — исполняет задачи доставки. |
| `bot-beat` | Celery beat — планировщик (диспетчер очереди и синхронизация каталога). |
| `frontend` | Контейнер мини-приложения (Vite, сборка из соседнего `../max-frontend`). |
| `gateway` | Nginx-балансировщик: `/api` → `bot-app`, остальное → `frontend`; публикует порты `8080:80` и `8443:443`. |
| `redis` | Redis с включённым AOF (журнал на диск) — брокер Celery, лимиты, denylist, кэш. |
| `postgres` | PostgreSQL 16 — основное хранилище. |

> Redis публикуется на хосте как `6379:6379`. Если порт уже занят локальным Redis — остановите конфликтующий
> процесс или измените левую часть маппинга в `docker-compose.yml` (внутри compose-сети адрес `redis://redis:6379`
> не меняется).

### 11.2. Локально (без Docker)

```powershell
poetry install                     # установка зависимостей
poetry run alembic upgrade head    # применение миграций (нужны запущенные PostgreSQL и Redis)
poetry run uvicorn app.main:app --reload   # запуск API
```

Фоновую обработку при локальном запуске поднимают отдельными процессами:

```powershell
poetry run celery -A app.worker.celery_app:celery_app worker --loglevel=INFO
poetry run celery -A app.worker.celery_app:celery_app beat --loglevel=INFO
```

---

## 12. Фронтенд (мини-приложение)

Клиент мини-приложения вынесен в отдельный проект `max-frontend` (Vite + React + TypeScript). В режиме разработки
dev-сервер фронта поднимается на `http://localhost:5173` и обращается к этому бэкенду по `http://localhost:8000`.
Не забудьте указать URL фронта в `CORS_ALLOW_ORIGINS` в `.env` бэкенда (домены `web.max.ru`, `max.ru` и
`maxbotpnipu.ru` добавляются в коде автоматически).

---

## 13. Продакшен (краткий чеклист)

- Применить миграции после деплоя (`alembic upgrade head`; в compose — сервис `migrate`).
- Мониторинг готовности: `GET /health/ready` (БД + Redis); в Docker — healthcheck `bot-app`.
- `AUTH_COOKIE_SECURE=true`, работа по HTTPS; `JWT_SECRET` и `DEAN_ACCESS_PASSWORD_SHA256` — только из секретов.
- `CORS_ALLOW_ORIGINS` — только домены мини-приложения (через запятую).
- `STARTUP_BROADCAST_ENABLED=false` — не рассылать сообщение во все чаты при каждом рестарте.
- `AUTH_SESSION_PROBE_ENABLED=false` — отключить диагностический `/auth/max/session-probe`.
- Том `storage/uploads` смонтирован и доступен и API, и воркеру.
- Не публиковать порты `5432`/`6379` наружу; сменить пароль PostgreSQL в проде.
- Сверка замечаний ревью: [`документация/СВЕРКА_ЗАМЕЧАНИЙ_РЕВЬЮ.md`](../документация/СВЕРКА_ЗАМЕЧАНИЙ_РЕВЬЮ.md).

---

## 14. Тесты

```powershell
poetry run pytest -q
```

Тесты лежат в каталоге `tests/` (единственный `testpaths` в `pytest.ini`):

| Файл | Что проверяет |
|------|---------------|
| `test_jwt_token_service.py` | PyJWT: набор claims, `leeway`, отклонение подделанного `aud`. |
| `test_password_attempt_guard.py` | lockout, backoff, сброс счётчиков при успешном входе. |
| `test_delivery_queue_claim.py` | атомарный захват очереди `FOR UPDATE SKIP LOCKED`. |
| `test_delivery_service.py`, `test_delivery_router_openapi.py` | логика доставки и корректность схемы OpenAPI. |
| `test_media_validation.py` | лимиты размера и проверка «магических байтов». |
| `test_startup_broadcast.py` | стартовая рассылка. |
| `test_auth_user_cache_rebuild.py` | «быстрый путь» через Redis и пересборка detached `User`. |

> На Windows с **pyenv-win** должна быть выбрана версия Python (в репозитории есть `.python-version`), иначе
> `poetry run` может падать на shim `python.BAT`.

---

## 15. Правила написания кода

Свод правил: [`документация/ПРАВИЛА_КОДА.md`](../документация/ПРАВИЛА_КОДА.md). По слоям — README в каждой папке
`app/**/README.md` (начните с [`app/README.md`](app/README.md)).

- Слои строго: router → service → repository; исключения превращаются в HTTP-ответы только в
  [`app/api/exception_handlers.py`](app/api/exception_handlers.py).
- Авторизация: [`docs/AUTH_REQUIREMENTS.md`](docs/AUTH_REQUIREMENTS.md); Redis с AOF — для denylist, Celery и кэша.
- Перед `push`: `poetry run pytest -q`; публикация в GitLab — каталог `max-backend`, не корень монорепозитория.

### Связанная документация

- [`app/README.md`](app/README.md) — карта слоя `app` и сквозной поток данных.
- [`документация/МЕДИА_И_STORAGE.md`](../документация/МЕДИА_И_STORAGE.md) — медиа и хранилище.
- [`документация/ОЧЕРЕДЬ_ДОСТАВКИ_FOR_UPDATE_SKIP_LOCKED.md`](../документация/ОЧЕРЕДЬ_ДОСТАВКИ_FOR_UPDATE_SKIP_LOCKED.md) — очередь доставки.
- [`документация/RETRY_ОЧЕРЕДИ_ДОСТАВКИ.md`](../документация/RETRY_ОЧЕРЕДИ_ДОСТАВКИ.md) — стратегия повторов.
- [`документация/ИСТОРИЯ_ОТПРАВКИ.md`](../документация/ИСТОРИЯ_ОТПРАВКИ.md) — журнал отправок.
- [`документация/ПОЯСНИТЕЛЬНАЯ_ЗАПИСКА_К_ДИАГРАММАМ_C4.md`](../документация/ПОЯСНИТЕЛЬНАЯ_ЗАПИСКА_К_ДИАГРАММАМ_C4.md) — диаграммы архитектуры.
