# Слой `app`: карта runtime-кода бэкенда

## Что это за слой и зачем он нужен

`app` — это **runtime** приложения, то есть весь код, который реально работает во время выполнения сервиса. Здесь
собраны все его рабочие части: HTTP API (приём и обработка запросов из интернета), бизнес-логика (правила
предметной области рассылок), доступ к базе данных, интеграция с внешним MAX Platform API и фоновые задачи Celery.

Этот документ — «карта»: он объясняет назначение каждого подкаталога, его место в общей архитектуре, ключевые
файлы и классы, а также показывает, как данные проходят через систему от запроса до доставки сообщения. Общий
обзор всего бэкенда (запуск, конфигурация, развёртывание) — в [`../README.md`](../README.md).

> Если вы читаете проект впервые: ниже каждый технический термин при первом упоминании поясняется простыми
> словами. У большинства подкаталогов есть собственный, более подробный README — ссылки приведены в
> соответствующих разделах.

---

## Принцип многослойной архитектуры

Код намеренно разбит на **слои** — независимые уровни ответственности. Это упрощает чтение, тестирование и
изменение: каждый слой решает одну задачу и не знает лишнего о соседях. Запрос проходит слои строго в одну
сторону:

```
        HTTP-запрос (браузер / мини-приложение)
                       │
                       ▼
   ┌───────────────────────────────────────────────┐
   │  api/routers      — приём запроса, проверка     │   «контракт» с внешним миром
   │  api/dto          — формы входных/выходных данных│
   └───────────────────────┬───────────────────────┘
                           ▼
   ┌───────────────────────────────────────────────┐
   │  api/services     — бизнес-логика (правила)     │   «что делать»
   └───────────────────────┬───────────────────────┘
                           ▼
   ┌───────────────────────────────────────────────┐
   │  repositories     — доступ к данным через ORM   │   «как достать/сохранить»
   │  models           — описание таблиц БД          │
   └───────────────────────┬───────────────────────┘
                           ▼
            PostgreSQL · Redis · MAX API · диск

   bot/      — клиент внешнего MAX API и приём входящих событий
   worker/   — фоновая отправка из очереди (Celery)
   core/     — конфигурация, DI-контейнер, сессии БД, безопасность
   storage/  — сохранение и валидация файлов на диске
   utils/    — общие утилиты (логирование, ограничитель частоты)
```

**Главное правило:** `api` не обращается к базе данных напрямую (только через сервисы и репозитории); фоновые
процессы (`worker`, `bot`) тоже работают через сервисы и репозитории, а не пишут SQL вручную. Единственная точка
входа HTTP — `main.py`, который подключает только `api_router` из `api/routers/registry.py`.

---

## Состав слоя `app` (по подкаталогам)

| Подкаталог | Назначение | Подробный README |
|------------|-----------|------------------|
| [`api`](api) | HTTP-контракты: роутеры (адреса), DTO (формы данных) и сервисы (бизнес-логика). | [`api/README.md`](api/README.md) |
| [`bot`](bot) | Адаптер внешнего MAX Platform API, доставка медиа и long polling входящих событий. | [`bot/README.md`](bot/README.md) |
| [`core`](core) | «Ядро»: конфигурация, DI-контейнер, подключение к БД, безопасность (JWT, пароль, cookie). | [`core/README.md`](core/README.md) |
| [`models`](models) | ORM-сущности домена (описания таблиц БД). | [`models/README.md`](models/README.md) |
| [`repositories`](repositories) | Доступ к данным через ORM (CRUD, пагинация, атомарный захват очереди). | [`repositories/README.md`](repositories/README.md) |
| [`storage`](storage) | Локальное хранилище файлов и валидация загружаемых медиа. | — |
| [`utils`](utils) | Общие утилиты: логирование и ограничитель частоты исходящих запросов. | [`utils/README.md`](utils/README.md) |
| [`worker`](worker) | Фоновая обработка очереди отправки (Celery worker + beat). | [`worker/README.md`](worker/README.md) |
| [`main.py`](main.py) | Точка входа: сборка приложения FastAPI. | — |

---

### `main.py` — точка входа приложения

Файл собирает приложение в строго определённом порядке: создаёт DI-контейнер (`create_container`), объект
`FastAPI` с заголовком и `lifespan`-хуком (код запуска/остановки), подключает CORS (правила доступа для сайтов
мини-приложения), затем настраивает rate limiter, DI (Dishka), глобальные обработчики исключений и схему
безопасности OpenAPI, и наконец подключает единый `api_router`. Бизнес-логики здесь нет — только композиция.

---

### `api` — HTTP-слой

Подробно: [`api/README.md`](api/README.md). Состоит из трёх частей.

**`api/routers`** ([`api/routers/README.md`](api/routers/README.md)) — роутеры, то есть группы HTTP-адресов
(*endpoint* — «конечная точка», один адрес+метод). Роутер только принимает запрос, проверяет его формат и
вызывает сервис; вычислений в нём нет.
- [`registry.py`](api/routers/registry.py) — агрегатор: собирает публичные роутеры (`auth`, `health`) и
  защищённые (`broadcast`, `delivery`, `chat`, `message`, `media`), оборачивая последние общей зависимостью
  `AUTH_REQUIRED` (требование валидного токена). `main.py` подключает только его.
- [`auth_router.py`](api/routers/auth_router.py) — вход/выход: `/auth/max/init|password|token|logout|me|session-probe`.
- [`delivery_router.py`](api/routers/delivery_router.py) — очередь: `send-now`, `schedule`, `cancel`, статус, список.
- [`message_router.py`](api/routers/message_router.py), [`chat_router.py`](api/routers/chat_router.py) — CRUD
  каталога сообщений и бесед (с POST-алиасами для прокси, режущих `PATCH`/`DELETE`).
- [`media_router.py`](api/routers/media_router.py) — загрузка файла `POST /media/upload`.
- [`broadcast_router.py`](api/routers/broadcast_router.py) — ручной запуск стартовой рассылки.
- [`health_router.py`](api/routers/health_router.py) — `/health` (жив) и `/health/ready` (готов: проверяет БД и Redis).
- [`dependencies.py`](api/routers/dependencies.py) — общие зависимости: `CURRENT_USER_DEPENDENCY` (получить
  текущего пользователя) и `AUTH_REQUIRED` (защита группы роутеров).

**`api/dto`** ([`api/dto/README.md`](api/dto/README.md)) — DTO (*Data Transfer Object* — «объект передачи
данных»): модели Pydantic, задающие точную форму входных и выходных данных API. Они автоматически валидируют
запросы (например, `chat_ids` без дублей, не более 100 штук) и формируют ответы. По одному файлу на домен:
`auth.py`, `delivery.py`, `message.py`, `chat.py`, `media.py`, `broadcast.py`.

**`api/services`** ([`api/services/README.md`](api/services/README.md)) — сервисы, то есть бизнес-логика
(use-case, «сценарии использования»). Они не знают про HTTP, Docker или DI — только про правила домена, поэтому
их удобно тестировать отдельно.
- [`auth_service.py`](api/services/auth_service.py) — оркестрация входа: проверка `initData`, пароля, выпуск и
  отзыв JWT, «быстрый путь» получения пользователя из кэша Redis.
- [`delivery_service.py`](api/services/delivery_service.py) — постановка в очередь, отмена, статус, постраничные
  списки; следит, чтобы пара «сообщение↔чат» не задваивалась.
- [`message_service.py`](api/services/message_service.py) — каталог сообщений: текст и вложения, проверка автора
  и прав на удаление.
- [`chat_service.py`](api/services/chat_service.py) — локальный каталог бесед и синхронизация со списком бесед MAX.
- [`media_service.py`](api/services/media_service.py) — приём файла, валидация, сохранение на диск и запись `MediaAsset`.
- [`broadcast_service.py`](api/services/broadcast_service.py) — стартовая рассылка по всем беседам из MAX API.

**`api/dependencies/auth.py`** ([`api/dependencies/auth.py`](api/dependencies/auth.py)) — мост между FastAPI и
авторизацией: функция `get_current_user` извлекает токен из заголовка `Authorization: Bearer` или из cookie и
просит `AuthService` вернуть ORM-объект `User`.

**`api/exception_handlers.py`** ([`api/exception_handlers.py`](api/exception_handlers.py)) — централизованное
превращение доменных исключений в HTTP-ответы. Например, `NotFoundException → 404`, `ValidationException → 422`,
`PasswordAttemptBlockedException → 429` с заголовком `Retry-After`, `MaxPlatformUnavailableException → 503`.
Благодаря этому роутеры не пишут `try/except` — сервис просто бросает исключение.

**`api/rate_limiter.py`** ([`api/rate_limiter.py`](api/rate_limiter.py)) — настройка SlowAPI: ограничение частоты
запросов по IP через Redis (стратегия «фиксированное окно»).

---

### `bot` — интеграция с внешним MAX Platform API

Подробно: [`bot/README.md`](bot/README.md). Это «адаптер» внешнего мира: код, который умеет разговаривать с
платформой MAX по HTTP.
- [`client.py`](bot/client.py) — класс `MaxApiClient`: отправка текста (`POST /messages`), получение списка
  бесед (`GET /chats`), выход из беседы, загрузка медиа (слот `POST /uploads` → multipart-выгрузка → сборка
  вложения). Учитывает ограничение MAX: одно файловое вложение на сообщение.
- [`media_delivery.py`](bot/media_delivery.py) — логика доставки вложений: группировка под лимиты MAX (несколько
  фото — одним сообщением; документы — по одному), кэширование «токена вложения» в Redis для повторной отправки в
  другие чаты, и повторы при ошибке `attachment.not.ready` (MAX ещё не обработал файл).
- [`long_polling.py`](bot/long_polling.py) — приём входящих событий (`GET /updates`): ответ справкой на `/start`
  и `bot_started`. Включается флагом `MAX_LONG_POLLING_ENABLED`.
- [`max_chat_payload.py`](bot/max_chat_payload.py) — разбор ответов MAX: извлечение `chat_id` и названия беседы
  из разнородных структур.

---

### `core` — ядро инфраструктуры и безопасности

Подробно: [`core/README.md`](core/README.md). Здесь нет бизнес-логики рассылок — только то, без чего не работает
само приложение.
- [`config.py`](core/config.py) — класс `Settings` (pydantic-settings): читает переменные среды из `.env` и
  окружения, приводит к типам, предоставляет производные свойства (список CORS-источников, множество админов и т.д.).
- [`container.py`](core/container.py) — DI-контейнер Dishka (`AppProvider`): описывает, как собрать каждый объект
  и в каком «времени жизни» (*scope*) — `APP` (один на процесс: `Settings`, движок БД, Redis, `MaxApiClient`,
  сервисы JWT/guard) или `REQUEST` (новый на каждый запрос: сессия БД, репозитории, прикладные сервисы).
- [`lifespan.py`](core/lifespan.py) — действия при старте/остановке: настройка логирования, запуск long polling,
  опциональная стартовая рассылка, корректное закрытие клиентов и контейнера.
- [`base.py`](core/base.py) — базовый класс ORM `Base`: автогенерация имени таблицы, единый `primary_key`,
  метки `created_at`/`updated_at`.
- [`db_helper.py`](core/db_helper.py), [`database.py`](core/database.py) — асинхронный «движок» PostgreSQL,
  фабрика сессий и выдача сессии на запрос с авто-`commit`/`rollback`.
- [`security.py`](core/security.py) — проверка подписи `initData` MAX (HMAC-SHA256) и сравнение SHA-256 пароля
  деканата в постоянном времени.
- [`jwt_token_service.py`](core/jwt_token_service.py) — выпуск и проверка JWT (PyJWT, HS256; claims `sub`,
  `max_user_id`, `iat`, `nbf`, `exp`, `iss`, `aud`, `jti`; учёт `leeway`).
- [`token_revocation_store.py`](core/token_revocation_store.py) — denylist отозванных токенов в Redis (по `jti`).
- [`password_attempt_guard.py`](core/password_attempt_guard.py) — защита от перебора пароля (счётчик, backoff,
  lockout — всё в Redis, без блокировки аккаунта в БД).
- [`auth_cookies.py`](core/auth_cookies.py) — установка/удаление HttpOnly cookie с токеном (авто-`Secure`/`SameSite`).
- [`request_context.py`](core/request_context.py) — хранение ID текущего пользователя на время запроса (для логов).
- [`openapi_security.py`](core/openapi_security.py) — добавление схемы Bearer и «замков» на защищённые пути в Swagger.
- [`exceptions.py`](core/exceptions.py) — доменные исключения (`NotFoundException`, `ValidationException`,
  `MaxPlatformUnavailableException` и др.), которые обрабатываются в `api/exception_handlers.py`.

---

### `models` — ORM-сущности домена

Подробно: [`models/README.md`](models/README.md). Каждый класс — это таблица в PostgreSQL. Все наследуют `Base`,
поэтому автоматически получают `primary_key`, `created_at`, `updated_at`.
- [`user.py`](models/user.py) — `User`: `max_user_id`, профиль, флаг `password_verified`.
- [`chat.py`](models/chat.py) — `Chat`: внешний `max_chat_id`, `title`, `is_active`.
- [`message.py`](models/message.py) — `Message`: `text`, автор, вложения через связь `media_links`.
- [`media_asset.py`](models/media_asset.py) — `MediaAsset`: путь к файлу, имя, MIME, размер, `max_upload_type`.
- [`message_media_link.py`](models/message_media_link.py) — `MessageMediaLink`: связь «сообщение↔вложение» с `sort_order`.
- [`delivery_queue.py`](models/delivery_queue.py) — `DeliveryQueue`: пара «сообщение↔чат», `scheduled_at`,
  `delivered_at`, `status`, `attempts`, `last_error` (уникальная пара message+chat).
- [`broadcast_log.py`](models/broadcast_log.py) — `BroadcastLog`: журнал попыток (кто, что, куда, `sent`/`failed`, источник).

---

### `repositories` — доступ к данным

Подробно: [`repositories/README.md`](repositories/README.md). Репозиторий — это объект, инкапсулирующий
SQL-запросы, чтобы сервисы не писали SQL напрямую.
- [`base_repository.py`](repositories/base_repository.py) — `BaseRepository`: общие CRUD-операции, поиск по
  условиям, пагинация, массовые операции.
- [`delivery_queue_repository.py`](repositories/delivery_queue_repository.py) — ключевой метод
  `claim_due_pending_for_dispatch`: атомарный захват «созревших» задач через `SELECT … FOR UPDATE SKIP LOCKED`,
  что исключает двойную отправку при нескольких воркерах. Здесь же — постраничные выборки очереди и истории.
- Остальные (`user_`, `chat_`, `message_`, `message_media_link_`, `media_asset_`, `broadcast_`,
  `auth_user_cache_repository.py`) — доступ к соответствующим таблицам и кэшу пользователя в Redis.

---

### `storage` — файлы на диске

- [`local_media_storage.py`](storage/local_media_storage.py) — `LocalMediaStorage`: потоковая запись файла
  чанками по пути `storage/uploads/ГГГГ/ММ/ДД/{uuid}.{ext}` с контролем лимита размера и защитой от выхода за
  пределы корневого каталога.
- [`media_validation.py`](storage/media_validation.py) — проверка расширения, «магических байтов» (сигнатуры
  содержимого, чтобы расширение совпадало с реальным форматом) и лимитов; определение `max_upload_type`
  (`image`/`video`/`audio`/`file`) для MAX API.

---

### `utils` — общие утилиты

Подробно: [`utils/README.md`](utils/README.md).
- [`logger.py`](utils/logger.py) — настройка структурированного логирования (structlog).
- [`rate_limiter.py`](utils/rate_limiter.py) — `SimpleRateLimiter`: пауза между **исходящими** вызовами MAX API
  (ограничение RPS), чтобы не упереться в лимиты платформы. Это не то же, что SlowAPI: SlowAPI ограничивает
  входящие запросы по IP, а `SimpleRateLimiter` — темп исходящих запросов бота.

---

### `worker` — фоновая обработка

Подробно: [`worker/README.md`](worker/README.md). Фон нужен, чтобы отправка не блокировала HTTP-запрос.
- [`celery_app.py`](worker/celery_app.py) — конфигурация Celery (брокер и backend — Redis) и расписание `beat`:
  диспетчер очереди (`dispatch_due_delivery_queue_items`) каждые `CELERY_QUEUE_POLL_INTERVAL_SEC` секунд и
  синхронизация каталога бесед (`sync_bot_chats_into_catalog`) каждые `CHAT_CATALOG_SYNC_INTERVAL_SEC` секунд.
- [`tasks.py`](worker/tasks.py) — сами задачи: диспетчер (захват due-записей и постановка отправок),
  `send_delivery_queue_item` (отправка одной задачи с повторами при временных ошибках) и синхронизация каталога.

---

## Сквозной поток данных

### Сценарий А. «Отправить сообщение с фото через 1 час в две беседы»

1. **Загрузка файла.** Клиент вызывает `POST /media/upload`. `media_router` → `MediaService` валидирует файл
   (расширение, магические байты, размер), `LocalMediaStorage` сохраняет его на диск, в БД создаётся `MediaAsset`.
   В ответ приходит `media_asset_id`.
2. **Создание заготовки.** Клиент вызывает `POST /messages` с текстом и `media_asset_ids[]`. `message_router` →
   `MessageService` создаёт `Message` и связи `MessageMediaLink`. Возвращается `message_primary_key`.
3. **Планирование.** Клиент вызывает `POST /deliveries/schedule` с `message_primary_key`, `chat_ids` (внешние
   `max_chat_id`) и `scheduled_at`. `delivery_router` → `DeliveryService` проверяет существование `Message`,
   убеждается, что все беседы есть в каталоге и включены, и создаёт строки `DeliveryQueue` со статусом `pending`.
4. **Диспетчеризация.** Когда наступает `scheduled_at`, `Celery Beat` запускает диспетчер; тот атомарно
   (`FOR UPDATE SKIP LOCKED`) захватывает созревшие строки, переводит их `pending → queued` и для каждой ставит
   задачу отправки.
5. **Отправка.** `Worker` загружает вложение в MAX (`bot/media_delivery.py`), группирует под лимиты платформы,
   отправляет текст и медиа через `MaxApiClient`, обновляет `DeliveryQueue.status` (`processing → sent` или
   `failed`/`retrying`) и пишет `BroadcastLog`.
6. **Наблюдение.** Клиент может узнать статус через `GET /deliveries/{id}` или увидеть всю очередь и историю
   через `GET /deliveries?scope=queue|history`.

### Сценарий Б. «Вход в мини-приложение»

1. `POST /auth/max/init` → `AuthService` проверяет подпись `initData`; если пароль ещё не подтверждён — ответ
   `password_required: true`.
2. `POST /auth/max/password` → `AuthService` проверяет пароль деканата под защитой `PasswordAttemptGuard`, при
   успехе ставит `password_verified=true` и выпускает JWT (cookie + тело ответа).
3. Любой защищённый запрос → `get_current_user` достаёт токен из cookie/заголовка, `AuthService` декодирует JWT,
   проверяет denylist по `jti` и возвращает `User` (по возможности из кэша Redis).
4. `POST /auth/max/logout` → `jti` заносится в denylist, `password_verified` сбрасывается, cookie удаляется.

---

## Ключевые объекты домена (кратко)

- `Message` — «что отправлять» (текст и/или вложения через `message_media_links`).
- `MediaAsset` — файл на диске + метаданные в БД.
- `Chat` — «куда отправлять» (внешний `max_chat_id` + внутренний `primary_key`).
- `DeliveryQueue` — «когда и в каком статусе отправка».
- `BroadcastLog` — «чем закончилась попытка отправки».

---

## Безопасность (сводка для этого слоя)

- **Вход:** `auth_router` → `AuthService` → проверка `initData` (HMAC) + пароль деканата.
- **Сессия:** JWT в HttpOnly cookie или заголовке Bearer; `get_current_user` → «быстрый путь» Redis → `AuthService`.
- **Пароль:** `PasswordAttemptGuard` (Redis, идентификатор по `max_user_id`).
- **Защита API:** общая зависимость `AUTH_REQUIRED` в `api/routers/registry.py` на `messages`/`chats`/
  `deliveries`/`media`/`broadcast`.
- **Ограничение входящего трафика:** SlowAPI + Redis (по IP); исходящего к MAX — `SimpleRateLimiter`.
- **Swagger login:** `POST /auth/max/token`. Сверка требований: [`../docs/AUTH_REQUIREMENTS.md`](../docs/AUTH_REQUIREMENTS.md).

---

## Важные замечания

- Схема БД управляется Alembic (см. [`../README.md`](../README.md), раздел «Миграции»); ORM-модели — источник
  истины для схемы.
- Фоновая обработка изолирована в `worker`/`bot`: HTTP-слой остаётся быстрым и не ждёт внешних вызовов.
- Очередь доставки реляционная (в PostgreSQL), а не в Redis: это даёт надёжность и наблюдаемость через SQL.

---

## Правила написания кода

Свод: [`../../документация/ПРАВИЛА_КОДА.md`](../../документация/ПРАВИЛА_КОДА.md).

- Не смешивать слои: `api` не ходит в ORM напрямую; `worker`/`bot` — через сервисы и репозитории.
- Точка входа HTTP — `main.py` → только `api_router` из `registry.py`.
- Новая доменная сущность = модель + репозиторий + сервис + DTO + роутер + README слоя.
- Доменные ошибки бросаются в сервисах и превращаются в HTTP-ответы только в `api/exception_handlers.py`.
