# Ядро инфраструктуры (`core`)

## Что это за каталог и зачем он нужен

Каталог `core` — это **инфраструктурный слой** («ядро») бэкенда. Под инфраструктурой
понимают служебный код, который не относится к бизнес-задачам рассылки напрямую,
но без которого приложение не может работать: чтение настроек, подключение к базе
данных и Redis, выпуск и проверка токенов входа, защита формы ввода пароля и сборка
всех компонентов воедино.

Чтобы читать дальше было проще, поясним несколько терминов простыми словами:

- **PostgreSQL** — реляционная база данных (хранилище таблиц со строками и
  столбцами), где приложение постоянно хранит пользователей, сообщения, чаты и
  очередь доставки.
- **Redis** — быстрое хранилище «ключ → значение» в оперативной памяти. Здесь оно
  используется как временная память: счётчики попыток ввода пароля, чёрный список
  отозванных токенов, кэш данных о пользователе. Данные в Redis обычно живут
  ограниченное время (TTL — time to live, «время жизни»).
- **JWT** (JSON Web Token) — компактная строка-«пропуск», которую сервер выдаёт
  пользователю после входа. Внутри неё лежат подписанные данные (claims —
  «утверждения»), по которым сервер при каждом запросе понимает, кто это и не
  истёк ли пропуск.
- **DI** (Dependency Injection, «внедрение зависимостей») — приём, при котором
  объект не создаёт свои зависимости сам, а получает их готовыми извне. Это
  отделяет бизнес-логику от того, как именно создаются подключения и клиенты.
- **ORM** (Object-Relational Mapping) — библиотека (здесь SQLAlchemy), которая
  превращает строки таблиц в объекты Python и обратно, чтобы не писать SQL вручную.
- **Сессия** (`AsyncSession`) — рабочая «единица общения» с базой в рамках одного
  запроса: внутри неё накапливаются изменения и затем фиксируются (commit) либо
  откатываются (rollback).

### Место в архитектуре

`core` находится **под** прикладными слоями. Над ним расположены:

- слой репозиториев (`app/repositories`) — доступ к данным;
- слой сервисов (`app/api/services`) — бизнес-логика (use-case, «сценарии
  применения»);
- слой роутеров (`app/api/routers`) — HTTP-эндпоинты;
- worker (`app/worker`) — фоновые задачи Celery (отложенная отправка сообщений).

Все эти слои обращаются к `core` за настройками, сессией БД, токенами и т. д., но
сам `core` про их бизнес-логику ничего не знает. Такое направление зависимостей
(«сверху вниз») делает ядро переиспользуемым и легко тестируемым.

---

## Файлы каталога

### `config.py` — конфигурация приложения

Файл содержит класс `Settings` (наследник `BaseSettings` из библиотеки
**pydantic-settings**). Pydantic читает значения переменных окружения из файла
`.env` и из системного окружения процесса, проверяет их типы и подставляет
значения по умолчанию там, где переменная не задана. Образец всех переменных —
в [`.env.example`](../../.env.example).

Параметр `model_config` задаёт правила чтения:

- `env_file=".env"`, `env_file_encoding="utf-8"` — откуда и в какой кодировке читать;
- `extra="ignore"` — лишние, неописанные переменные в `.env` молча игнорируются
  (не приводят к ошибке);
- `populate_by_name=True` — поля можно заполнять как по имени поля, так и по
  псевдониму (`alias`), указанному в `Field(...)`.

Каждое поле объявлено с псевдонимом (`alias="ИМЯ_ПЕРЕМЕННОЙ"`) — это имя
переменной в `.env`. Ниже параметры сгруппированы по смыслу.

#### Группа «MAX API» (внешний мессенджер)

| Переменная (`alias`) | Поле | По умолчанию | Назначение |
| --- | --- | --- | --- |
| `MAX_TOKEN` | `max_token` | — (обязательно) | Токен бота для авторизации в MAX API. |
| `MAX_API_BASE_URL` | `max_api_base_url` | `https://platform-api.max.ru` | Базовый URL платформенного API MAX. |
| `MAX_REQUEST_TIMEOUT` | `max_request_timeout` | `10.0` | Таймаут (сек.) одного HTTP-запроса к MAX. |
| `MAX_BROADCAST_RPS` | `max_broadcast_rps` | `10.0` | Ограничение исходящей скорости (запросов в секунду) при рассылке. |
| `MAX_LONG_POLLING_ENABLED` | `max_long_polling_enabled` | `false` | Включает фоновый приём входящих обновлений от MAX (long polling). |
| `CHAT_CATALOG_SYNC_INTERVAL_SEC` | `chat_catalog_sync_interval_sec` | `60` | Период (сек.) авто-синхронизации каталога бесед: когда бота добавляют в беседу, она появляется в каталоге. |

> Long polling — способ получать обновления: клиент держит «долгий» HTTP-запрос
> открытым, пока у сервера не появятся новые события.

#### Группа «Логирование и ограничение частоты запросов»

| Переменная | Поле | По умолчанию | Назначение |
| --- | --- | --- | --- |
| `LOG_LEVEL` | `log_level` | `INFO` | Уровень детализации логов (`DEBUG`, `INFO`, …). |
| `API_RATE_LIMIT_READ` | `api_rate_limit_read` | `120/minute` | Лимит на читающие запросы к API (формат библиотеки SlowAPI). |
| `API_RATE_LIMIT_WRITE` | `api_rate_limit_write` | `30/minute` | Лимит на изменяющие запросы к API. |

#### Группа «Celery / диспетчер очереди»

Celery — система фоновых задач; «диспетчер» периодически забирает из очереди
сообщения, которым пора отправляться.

| Переменная | Поле | По умолчанию | Назначение |
| --- | --- | --- | --- |
| `CELERY_QUEUE_POLL_INTERVAL_SEC` | `celery_queue_poll_interval_sec` | `5` | Как часто (сек.) диспетчер опрашивает очередь доставки. |
| `CELERY_DISPATCH_BATCH_SIZE` | `celery_dispatch_batch_size` | `100` | Сколько записей очереди диспетчер забирает за один проход. |

#### Группа «Стартовое сообщение и диагностика»

| Переменная | Поле | По умолчанию | Назначение |
| --- | --- | --- | --- |
| `STARTUP_BROADCAST_TEXT` | `startup_broadcast_text` | `Бот запущен и готов к работе.` | Текст сообщения при старте API. |
| `STARTUP_BROADCAST_ENABLED` | `startup_broadcast_enabled` | `true` | Слать ли это сообщение во все чаты при каждом запуске. В проде держать `false`, иначе каждый деплой рассылает текст. |
| `AUTH_SESSION_PROBE_ENABLED` | `auth_session_probe_enabled` | `false` | Включает диагностический эндпоинт проверки cookie (для отладки HTTPS/ngrok). В проде — `false`. |

#### Группа «Подключения: Redis и PostgreSQL»

| Переменная | Поле | По умолчанию | Назначение |
| --- | --- | --- | --- |
| `REDIS_URL` | `redis_url` | `redis://localhost:6379/0` | Строка подключения к Redis. |
| `DATABASE_URL` | `database_url` | `postgresql+asyncpg://maxbot:maxbot@localhost:5432/maxbot` | Строка подключения к PostgreSQL через асинхронный драйвер `asyncpg`. |

#### Группа «Аутентификация и JWT»

«Деканат» — условная роль администратора рассылок; вход в мини-приложение
дополнительно защищён паролем деканата.

| Переменная | Поле | По умолчанию | Назначение |
| --- | --- | --- | --- |
| `AUTH_MAX_INIT_DATA_TTL_SECONDS` | `auth_max_init_data_ttl_seconds` | `3600` | Сколько секунд считается «свежей» подпись `initData` от MAX. |
| `DEAN_ACCESS_PASSWORD_SHA256` | `dean_access_password_sha256` | — (обязательно) | SHA-256-хэш пароля деканата (сам пароль в коде не хранится). |
| `JWT_SECRET` | `jwt_secret` | — (обязательно) | Секрет для подписи JWT по алгоритму HS256. |
| `JWT_ACCESS_TOKEN_TTL_MINUTES` | `jwt_access_token_ttl_minutes` | `480` | Срок жизни access-токена (минуты). |
| `JWT_ISSUER` | `jwt_issuer` | `max-broadcast-api` | Издатель токена (claim `iss`). |
| `JWT_AUDIENCE` | `jwt_audience` | `max-broadcast-miniapp` | Получатель токена (claim `aud`). |
| `JWT_LEEWAY_SECONDS` | `jwt_leeway_seconds` | `60` | Допуск рассинхрона часов между серверами при проверке `iat`/`nbf`/`exp`. |

#### Группа «Защита ввода пароля от перебора»

| Переменная | Поле | По умолчанию | Назначение |
| --- | --- | --- | --- |
| `AUTH_PASSWORD_MAX_ATTEMPTS` | `auth_password_max_attempts` | `5` | Сколько неудачных попыток до временной блокировки. |
| `AUTH_PASSWORD_LOCKOUT_SECONDS` | `auth_password_lockout_seconds` | `900` | Длительность блокировки (сек.) после превышения лимита. |
| `AUTH_PASSWORD_FAILURE_WINDOW_SECONDS` | `auth_password_failure_window_seconds` | `900` | Окно (сек.), в котором считаются неудачи. |
| `AUTH_PASSWORD_BACKOFF_SECONDS` | `auth_password_backoff_seconds` | `1,5,30,300` | Растущие паузы между попытками (через запятую). |
| `AUTH_PASSWORD_IP_RATE_LIMIT` | `auth_password_ip_rate_limit` | `15/minute` | Лимит попыток по IP-адресу. |

#### Группа «CORS и cookie»

CORS (Cross-Origin Resource Sharing) — правила, разрешающие браузеру обращаться к
API с другого домена. Cookie — небольшой фрагмент данных, который браузер хранит
и шлёт обратно на сервер.

| Переменная | Поле | По умолчанию | Назначение |
| --- | --- | --- | --- |
| `CORS_ALLOW_ORIGINS` | `cors_allow_origins` | `http://localhost:5173` | Разрешённые источники (через запятую). |
| `AUTH_COOKIE_NAME` | `auth_cookie_name` | `max_access_token` | Имя cookie с access-токеном. |
| `AUTH_COOKIE_SECURE` | `auth_cookie_secure` | `false` | Помечать ли cookie как `Secure` (только по HTTPS). |
| `AUTH_COOKIE_SAMESITE` | `auth_cookie_samesite` | `lax` | Политика `SameSite` cookie (`lax`/`strict`/`none`). |
| `AUTH_COOKIE_PATH` | `auth_cookie_path` | `/api` | Путь, для которого действует cookie (под Vite-прокси запросы идут на `/api/...`). |
| `AUTH_ADMIN_MAX_USER_IDS` | `auth_admin_max_user_ids` | `""` | ID администраторов MAX через запятую (могут удалять любые сообщения). |

#### Группа «Доставка и медиа»

Здесь собраны параметры планирования доставки, лимиты размеров файлов и тонкая
настройка повторных попыток отправки вложений в MAX.

| Переменная | Поле | По умолчанию | Назначение |
| --- | --- | --- | --- |
| `DELIVERY_SCHEDULE_MIN_FUTURE_SECONDS` | `delivery_schedule_min_future_seconds` | `1` | Минимальный отступ в будущее для запланированной доставки. |
| `DELIVERY_MAX_CHAT_IDS_PER_REQUEST` | `delivery_max_chat_ids_per_request` | `100` | Лимит чатов в одном запросе на рассылку. |
| `DELIVERY_MAX_RETRIES` | `delivery_max_retries` | `5` | Максимум повторов сетевой отправки. |
| `DELIVERY_RETRY_BACKOFF_MAX_SECONDS` | `delivery_retry_backoff_max_seconds` | `300` | Потолок задержки между повторами доставки. |
| `DELIVERY_ATTACHMENT_POST_UPLOAD_DELAY_IMAGE` | `delivery_attachment_post_upload_delay_image` | `0.0` | Пауза после загрузки изображения перед отправкой. |
| `DELIVERY_ATTACHMENT_POST_UPLOAD_DELAY_FILE` | `delivery_attachment_post_upload_delay_file` | `3.0` | Пауза после загрузки документа (защита от `attachment.not.ready`). |
| `DELIVERY_ATTACHMENT_POST_UPLOAD_DELAY_AUDIO` | `delivery_attachment_post_upload_delay_audio` | `1.5` | Пауза после загрузки аудио. |
| `DELIVERY_ATTACHMENT_POST_UPLOAD_DELAY_VIDEO` | `delivery_attachment_post_upload_delay_video` | `2.0` | Пауза после загрузки видео. |
| `DELIVERY_ATTACHMENT_SEND_RETRY_DELAYS` | `delivery_attachment_send_retry_delays` | `2,5,10,15,25` | Паузы (сек.) между повторами `POST /messages` при `attachment.not.ready`. |
| `DELIVERY_ATTACHMENT_NOT_READY_RETRY_MIN_SECONDS` | `delivery_attachment_not_ready_retry_min_seconds` | `10` | Минимальная задержка Celery-retry при `attachment.not.ready`. |
| `DELIVERY_ATTACHMENT_MULTI_EXTRA_SECONDS` | `delivery_attachment_multi_extra_seconds` | `2.0` | Устарело: см. `DELIVERY_MULTI_MESSAGE_GAP_SECONDS`. |
| `DELIVERY_MULTI_MESSAGE_GAP_SECONDS` | `delivery_multi_message_gap_seconds` | `1.0` | Пауза между отдельными сообщениями при 2+ вложениях. |
| `MEDIA_UPLOAD_ROOT` | `media_upload_root` | `storage/uploads` | Корневая папка для загруженных файлов. |
| `MEDIA_UPLOAD_CHUNK_SIZE` | `media_upload_chunk_size` | `65536` | Размер блока (байт) при потоковом сохранении файла. |
| `MEDIA_IMAGE_MAX_BYTES` | `media_image_max_bytes` | `10 МБ` | Лимит размера изображения. |
| `MEDIA_VIDEO_MAX_BYTES` | `media_video_max_bytes` | `50 МБ` | Лимит размера видео. |
| `MEDIA_AUDIO_MAX_BYTES` | `media_audio_max_bytes` | `20 МБ` | Лимит размера аудио. |
| `MEDIA_FILE_MAX_BYTES` | `media_file_max_bytes` | `20 МБ` | Лимит размера прочих файлов. |
| `MEDIA_MAX_UPLOAD_TIMEOUT_SECONDS` | `media_max_upload_timeout_seconds` | `120.0` | Таймаут multipart-загрузки в MAX (крупные документы). |
| `MEDIA_MAX_ATTACHMENT_TOKEN_CACHE_TTL` | `media_max_attachment_token_cache_ttl` | `3600` | Сколько секунд хранить в Redis токен вложения для повторного использования в других чатах. |

#### Вычисляемые свойства и методы `Settings`

Некоторые настройки задаются строкой, но в коде удобнее иметь готовый список или
множество. Для этого у `Settings` есть свойства (`@property`):

- `cors_allow_origins_list` — разбивает `CORS_ALLOW_ORIGINS` по запятым в список и
  всегда добавляет домены клиентов MAX (`https://maxbotpnipu.ru`,
  `https://web.max.ru`, `https://max.ru`), даже если их забыли указать в `.env`.
- `auth_admin_max_user_id_set` — превращает строку с ID администраторов в
  множество целых чисел; при пустой строке возвращает пустое множество.
- `is_admin_max_user_id(max_user_id)` — метод-проверка: входит ли указанный
  пользователь MAX в множество администраторов (возвращает `True`/`False`).
- `delivery_attachment_send_retry_delays_list` — список пауз (числа `float`) между
  повторами отправки вложения; при пустой строке возвращает запасной набор
  `[2.0, 5.0, 10.0, 15.0, 25.0]`.
- `auth_password_backoff_seconds_list` — список секунд ожидания после 1-й, 2-й и
  т. д. неудачной попытки; при пустой строке возвращает `[1, 5, 30, 300]`.

#### Функция `get_settings()`

Это функция-фабрика, обёрнутая декоратором `@lru_cache(maxsize=1)`. `lru_cache`
кэширует результат, поэтому объект `Settings` создаётся один раз за процесс, а все
последующие вызовы возвращают тот же экземпляр. Функция нужна коду, который
работает **вне** DI-контейнера (например, `db_helper.py`). Обязательные поля
(`MAX_TOKEN`, `JWT_SECRET`, `DEAN_ACCESS_PASSWORD_SHA256`) берутся из окружения, а
не передаются аргументами.

---

### `exceptions.py` — доменные исключения

Здесь объявлены **доменные** исключения — то есть ошибки на языке предметной
области, не привязанные к HTTP-кодам. Их перехватывает слой обработчиков ошибок
(`app/api/exception_handlers.py`) и превращает в нужные HTTP-ответы. Благодаря
этому сервисы и репозитории не зависят от веба и не дублируют коды состояния.

| Исключение | Когда возникает | Поле `detail` |
| --- | --- | --- |
| `NotFoundException` | Сущность не найдена в хранилище. | Необязательное пояснение (по умолчанию `"Not found"`). |
| `ValidationException` | Нарушен контракт бизнес-валидации входных данных (не HTTP-валидация). | Обязательный текст ошибки. |
| `SessionProbeDisabledException` | Обращение к диагностике cookie, когда она выключена (`AUTH_SESSION_PROBE_ENABLED=false`). | Нет. |
| `MaxPlatformUnavailableException` | Нет сетевого доступа (TCP/HTTPS) до `platform-api.max.ru` — частый симптом Docker bridge без выхода в интернет. | Подробное сообщение с подсказкой про egress / `network_mode: host`. |

---

### `jwt_token_service.py` — выпуск и проверка access-токенов

Файл реализует работу с access-JWT через библиотеку **PyJWT** по алгоритму
**HS256** (симметричная подпись общим секретом `JWT_SECRET`).

- **`JwtTokenError`** — исключение: токена нет, он просрочен, подпись неверна или
  он отозван (проверяется уже после декодирования).
- **`IssuedAccessToken`** — неизменяемый (`frozen`) датакласс-результат выпуска:
  - `token: str` — сама строка токена для клиента;
  - `jti: str` — уникальный идентификатор токена (нужен для отзыва);
  - `expires_at: int` — момент истечения в формате Unix-времени (секунды).
- **`JwtTokenService`** — сервис; в конструктор получает `Settings`, фиксирует
  алгоритм `HS256`. Используется в `AuthService` при логине и в проверке
  `get_current_user` при каждом запросе.
  - **`issue_access_token(user_primary_key, max_user_id) -> IssuedAccessToken`** —
    выпускает токен. Формирует набор claims:
    - `sub` — внутренний ID пользователя (subject);
    - `max_user_id` — ID пользователя в MAX;
    - `iat` — момент выпуска (issued at);
    - `nbf` — «не действителен до» (not before), равен `iat`;
    - `exp` — момент истечения (expiration), равен `iat + TTL`;
    - `jti` — случайный UUID токена;
    - `iss` / `aud` — издатель и получатель из настроек.
  - **`decode_access_token(token) -> dict`** — декодирует и проверяет токен.
    Контролирует `exp`, `iat`, `nbf`, `iss`, `aud` и подпись; учитывает допуск
    часов `JWT_LEEWAY_SECONDS`; явно отклоняет токены «из будущего». Требует
    присутствия claims `exp`, `iat`, `nbf`, `sub`, `jti` и дополнительно проверяет
    наличие `max_user_id` (иначе бросает `JwtTokenError`). Любая ошибка PyJWT
    оборачивается в `JwtTokenError`.

---

### `token_revocation_store.py` — чёрный список отозванных токенов

Реализует **denylist** (он же blocklist — «чёрный список») отозванных токенов в
Redis. Поскольку JWT нельзя «удалить» (он самодостаточен и живёт до `exp`), при
выходе из системы (logout) его идентификатор `jti` помещают в Redis. Если такой
ключ есть — токен считается отозванным, даже если по дате ещё действителен.

- Префикс ключей — `jwt:revoked:` (отдельное пространство имён).
- **`TokenRevocationStore(redis)`** — создаётся в `Scope.APP` с общим Redis-клиентом.
  - **`revoke(jti, expires_at_unix)`** — кладёт ключ `jwt:revoked:{jti}` со
    значением `1` и TTL, равным остатку жизни токена (`exp - now`, но не меньше 1
    секунды). За счёт TTL ключи не накапливаются: после истечения токена ключ сам
    исчезает.
  - **`is_revoked(jti) -> bool`** — проверяет наличие такого ключа в Redis.

---

### `password_attempt_guard.py` — защита пароля деканата от перебора

Файл защищает эндпоинт `POST /auth/max/password` от подбора пароля (brute force).
Стратегия построена **только на Redis** и сознательно **не меняет статус
пользователя в базе** — это исключает постоянную блокировку аккаунта и атаку типа
DoS (отказ в обслуживании) через чужие логины.

Идея в пяти шагах (см. docstring файла):

1. Идентификатор цели — стабильный SHA-256 от `max_user_id` (саму `initData`
   хэшировать целиком нельзя: она меняется из-за поля `auth_date`).
2. Счётчик неудач с окном TTL.
3. Растущая («экспоненциальная») задержка между попытками (backoff).
4. Временная блокировка (lockout) после превышения лимита.
5. При успешном входе все ключи цели стираются.

Ключи Redis разнесены по префиксам: `auth:pwd:failures:` (счётчик),
`auth:pwd:lockout:` (блокировка), `auth:pwd:backoff_until:` (момент, до которого
ждать).

- **`PasswordAttemptBlockedError`** — исключение «попытка запрещена». Несёт
  `retry_after_seconds` (через сколько можно повторить, минимум 1) и `reason`
  (`"lockout"` или `"backoff"`).
- **`PasswordAttemptGuard`** — неизменяемый датакласс с полями `redis` и `settings`;
  создаётся в `Scope.APP`.
  - **`identity_from_max_user_id(max_user_id) -> str`** (статический) — превращает
    `max_user_id` в стабильный SHA-256-идентификатор цели.
  - **`assert_can_attempt(identity)`** — проверяет, можно ли принять попытку.
    Сначала смотрит активную блокировку (`lockout`), затем — не истёк ли период
    задержки (`backoff`); при нарушении бросает `PasswordAttemptBlockedError`.
  - **`record_failure(identity) -> int`** — учитывает неудачу: увеличивает
    счётчик (`INCR`), при первой неудаче ставит TTL окна, вычисляет очередную
    паузу backoff по расписанию и сохраняет момент `backoff_until`. При достижении
    лимита включает `lockout` и удаляет ключ backoff (чтобы блокировка имела
    приоритет). Возвращает текущее число неудач.
  - **`record_success(identity)`** — атомарно (через Redis-пайплайн) удаляет все
    три ключа цели после успешного входа.

---

### `security.py` — проверка подписи `initData` и пароля деканата

Здесь реализована криптографическая проверка подлинности данных, которые
мини-приложение MAX (Web App) передаёт бэкенду.

- **`initData`** — строка, которую среда MAX передаёт в Web App. По алгоритму MAX
  её подпись считается как HMAC-SHA256 по отсортированным парам `key=value` (кроме
  пары `hash`), где секретом служит `HMAC("WebAppData", bot_token)`. Это
  гарантирует, что данные не подделаны.
- **`MaxInitDataValidationError`** — исключение при неверной подписи или формате.
- **`_parse_init_data_pairs(init_data)`** (внутренняя) — разбирает query-string в
  список пар `(ключ, значение)` с URL-декодированием.
- **`validate_max_init_data(init_data, settings) -> dict`** — основная функция:
  1. находит ровно одну пару `hash`;
  2. сортирует прочие пары по ключу и склеивает их через перевод строки;
  3. вычисляет HMAC-подпись секретным ключом из токена бота;
  4. сравнивает её с присланным `hash` в постоянное время
     (`hmac.compare_digest`, защита от атак по времени);
  5. проверяет «свежесть» по `auth_date` и `AUTH_MAX_INIT_DATA_TTL_SECONDS`;
  6. разбирает поле `user` как JSON.
  Возвращает словарь `{auth_date, query_id, user}`.
- **`verify_dean_password(password, settings) -> bool`** — считает SHA-256 от
  введённого пароля и сравнивает с `DEAN_ACCESS_PASSWORD_SHA256` (тоже в
  постоянное время). Сам пароль на сервере не хранится — только его хэш.

---

### `auth_cookies.py` — HttpOnly-cookie для access-токена

Модуль кладёт access-JWT в cookie с флагом **HttpOnly** (такую cookie нельзя
прочитать из JavaScript — защита от кражи токена), а не в `localStorage` браузера.
Особое внимание уделено корректной работе мини-приложения в iframe десктопного
клиента MAX и за HTTPS-прокси (ngrok).

- **`_request_is_https(request)`** — определяет, пришёл ли запрос по HTTPS, глядя
  на заголовки `X-Forwarded-Proto`, `X-Forwarded-Ssl`, `Origin`, `Referer`.
- **`_cookie_secure(settings, request)`** — нужно ли ставить флаг `Secure`. Если в
  настройках включён — да; иначе включается автоматически для HTTPS (без `Secure`
  браузер не сохранит cookie по HTTPS).
- **`_is_cross_site_cookie_context(request)`** — распознаёт «межсайтовый» сценарий:
  мини-приложение в iframe, где `Origin` (например `web.max.ru`) не совпадает с
  хостом запроса.
- **`_cookie_samesite(settings, request, secure)`** — выбирает политику `SameSite`.
  Если в настройках `none` — оставляет `none`; для HTTPS и межсайтового контекста
  тоже переключает на `none` (что требует `Secure`).
- **`set_auth_cookie(response, access_token, expires_at_unix, settings, request=None)`** —
  устанавливает cookie: имя из настроек, `max_age` = остаток жизни токена,
  `httponly=True`, флаги `secure`/`samesite` рассчитываются динамически, `path` из
  настроек.
- **`clear_auth_cookie(response, settings, request=None)`** — удаляет cookie с теми
  же `path`/`secure`/`samesite`, что и при установке (иначе браузер её не удалит).

---

### `request_context.py` — контекст текущего запроса

Хранит ID текущего пользователя на время обработки одного HTTP-запроса через
**`contextvars`** — стандартный механизм Python для данных, привязанных к
контексту выполнения (в т. ч. асинхронному). Это позволяет писать ID пользователя
в логи и читать его в сервисах без повторного декодирования JWT.

- **`set_current_user_id(user_primary_key)`** — сохраняет внутренний ID пользователя.
- **`get_current_user_id() -> int | None`** — возвращает ID или `None`, если
  авторизация ещё не выполнялась.

---

### `openapi_security.py` — описание Bearer-аутентификации в Swagger

Настраивает схему безопасности **Bearer JWT** в автодокументации OpenAPI (Swagger
UI), чтобы в интерфейсе появилась кнопка «Authorize». Токен получают через
`POST /auth/max/token` и вставляют без префикса «Bearer ».

- **`BEARER_SECURITY_SCHEME_NAME = "BearerAuth"`** — имя схемы.
- **`_PUBLIC_PATH_SUFFIXES`** — список публичных путей (логин, health-проверки,
  session-probe), на которые «замок» в Swagger не ставится.
- **`configure_openapi_bearer_security(app)`** — подменяет метод `app.openapi`:
  добавляет в схему компонент `securitySchemes` (тип `http`, схема `bearer`,
  формат `JWT`) и проставляет требование security на всех операциях, кроме
  публичных путей. Результат кэшируется в `app.openapi_schema`.

---

### `db_helper.py` — движок и фабрика сессий БД

Инфраструктурная обёртка над PostgreSQL.

- Читает кэшированный конфиг через `get_settings()`.
- **`DatabaseHelper(url, echo=False)`** — хранит:
  - `engine: AsyncEngine` — асинхронный «движок» SQLAlchemy с `pool_pre_ping=True`
    (перед выдачей соединения из пула оно проверяется «живо ли» — защита от
    «протухших» соединений);
  - `session_factory: async_sessionmaker[AsyncSession]` — фабрика сессий с
    `expire_on_commit=False` (объекты остаются доступными после `commit`, их поля
    не «протухают»).
- **`db_helper`** — единственный экземпляр (singleton) на процесс. Его использует
  DI-контейнер для предоставления движка, а также worker-задачи Celery, которые
  живут вне HTTP-цикла.

---

### `database.py` — управление транзакцией запроса

- **`get_session() -> AsyncGenerator[AsyncSession]`** — асинхронный генератор,
  который отдаёт сессию и управляет границами транзакции по принципу
  «unit of work» («единица работы»):
  - открывает сессию из `db_helper.session_factory`;
  - `yield session` — отдаёт её вызывающему коду;
  - при штатном завершении делает `commit` (фиксирует изменения);
  - при любом исключении делает `rollback` (откатывает) и пробрасывает ошибку
    дальше.

  Эту функцию DI-контейнер оборачивает в провайдер сессии для каждого запроса.

---

### `base.py` — базовый класс ORM-моделей

Объявляет корневой класс **`Base`** (наследник `DeclarativeBase` из SQLAlchemy),
от которого наследуются все таблицы проекта. `Base` помечен `__abstract__ = True`
(сам он не таблица, а шаблон) и решает три задачи:

1. **Имя таблицы из имени класса.** Метод `__tablename__` (директива
   `@declared_attr.directive`, вычисляется один раз при объявлении класса)
   переводит CamelCase в snake_case и ставит во множественное число:
   `BroadcastLog → broadcast_logs`. Учтены окончания `-analysis → -analyses` и
   `-y → -ies`, остальные получают `+s`.
2. **Единый первичный ключ `primary_key`** — целочисленный автоинкремент.
   `sort_order=-10` гарантирует, что он будет первым столбцом в схеме.
3. **Временны́е метки `created_at` и `updated_at`** типа `DateTime(timezone=True)`.
   Их проставляет и обновляет сама база данных (`server_default=func.now()`,
   `onupdate=func.now()`), а не Python — так значения консистентны по часам
   сервера БД даже при одновременной записи из нескольких воркеров.

Благодаря `Base` конкретным моделям не нужно вручную объявлять `primary_key`,
`created_at`, `updated_at` и имя таблицы.

---

### `container.py` — DI-контейнер (сборка приложения)

Описывает **граф зависимостей** приложения с помощью библиотеки **Dishka**.
Контейнер — это «завод», который умеет по типу выдать готовый объект, сам
подставив в него нужные зависимости. Бизнес-логика при этом не знает, как именно
создаются подключения и внешние клиенты.

#### Понятие Scope (область жизни объекта)

- **`Scope.APP`** — один объект на весь процесс приложения (создаётся однажды).
  Подходит для тяжёлых и переиспользуемых ресурсов.
- **`Scope.REQUEST`** — отдельный объект на каждый HTTP-запрос. Подходит для
  сессии БД и сервисов/репозиториев, которые с ней работают.

#### Класс `AppProvider` (провайдеры зависимостей)

Каждый метод с декоратором `@provide(...)` «умеет создавать» объект указанного
типа. Объекты `Scope.APP`:

- `provide_settings` → `Settings`;
- `provide_engine` → `AsyncEngine` (из `db_helper`);
- `provide_redis` → `Redis` (из `settings.redis_url`);
- `provide_max_client` → `MaxApiClient` (base URL / token / timeout из настроек);
- `provide_rate_limiter` → `SimpleRateLimiter` (ограничение RPS исходящих вызовов);
- `provide_jwt_token_service` → `JwtTokenService`;
- `provide_token_revocation_store` → `TokenRevocationStore`;
- `provide_password_attempt_guard` → `PasswordAttemptGuard`;
- `provide_auth_user_cache_repository` → `AuthUserCacheRepository` (TTL согласован
  с окном жизни JWT, но ограничен сверху часом).

Объекты `Scope.REQUEST`:

- `provide_session` → `AsyncSession` (через `get_session()`);
- репозитории: `BroadcastRepository`, `ChatRepository`, `MessageRepository`,
  `MessageMediaLinkRepository`, `MediaAssetRepository`, `DeliveryQueueRepository`,
  `UserRepository`;
- сервисы use-case: `BroadcastService`, `DeliveryService`, `ChatService`,
  `MessageService`, `MediaService`, `AuthService` — контейнер сам подставляет в их
  конструкторы нужные сессию, репозитории и настройки по типам аргументов.

#### Функция `create_container()`

Создаёт корневой асинхронный контейнер, объединяя `AppProvider` и
`FastapiProvider` (интеграция Dishka с FastAPI). Через него роутеры получают
зависимости с помощью `FromDishka` / `@inject`.

---

### `lifespan.py` — запуск и остановка приложения

Хотя файл относится к жизненному циклу FastAPI, он логически принадлежит ядру:
именно здесь контейнер «оживает».

- **`build_lifespan(container)`** возвращает асинхронный контекстный менеджер
  `lifespan(app)`, который FastAPI вызывает на старте и остановке:
  - **на старте:** кладёт контейнер в `app.state.container`; настраивает
    логирование по `LOG_LEVEL`; при `MAX_LONG_POLLING_ENABLED` запускает фоновую
    задачу long polling; при `STARTUP_BROADCAST_ENABLED` рассылает стартовое
    сообщение во все чаты через `BroadcastService` (в проде обычно выключено);
  - **на остановке:** отменяет задачу long polling, закрывает HTTP-клиент MAX
    (`MaxApiClient.aclose()`) и сам контейнер.

---

## Пример: как передаются зависимости

Роутер `message_router` **не создаёт** `MessageService` руками. За него это делает
`container.py`: контейнер создаёт сессию БД, нужные репозитории и сам
`MessageService`, после чего подставляет готовый сервис в обработчик запроса через
DI. Это и есть «внедрение зависимостей» на практике.

---

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../../документация/ПРАВИЛА_КОДА.md).

- `exceptions.py` — доменные типы для `exception_handlers.py`; не дублировать
  HTTP-коды в сервисах.
- JWT / cookie / отзыв токенов — только в `jwt_token_service.py`,
  `auth_cookies.py`, `token_revocation_store.py`.
- `get_current_user` в API зависит от `AuthService` через Dishka, не наоборот.
- OpenAPI security — `openapi_security.py`; любые настройки — только через
  `Settings` / `.env.example`.
- Новые параметры конфигурации добавляются полем `Settings` с `alias` и
  одновременно описываются в `.env.example` и в этом README.
