# Documentation — bot-max-pstu

Документация проекта рассылочного бота для деканата ПНИПУ на платформе MAX.

## Код приложения

Исходники ведутся в **локальном монорепозитории** (каталоги `max-backend/`, `max-frontend/`, `документация/`). На GitLab — **три отдельных репозитория**:

| Репозиторий | URL |
|-------------|-----|
| Backend | https://git.next-core.ru/project/bot-max-pstu/max-backend |
| Frontend | https://git.next-core.ru/project/bot-max-pstu/max-frontend |
| Документация | https://git.next-core.ru/project/kva/documentation |

Каталог `max-bot/` устарел и в `.gitignore`.

## Актуальные возможности (кратко)

- REST API: сообщения (текст + несколько вложений), беседы, очередь доставки (`scope=queue`), **история из `broadcast_logs`** (`scope=history`), стартовая рассылка.
- Авторизация MAX Mini App: `initData`, пароль деканата, **JWT в HttpOnly cookie** (mini app) или Bearer (`POST /auth/max/token` для Swagger); `get_current_user` + Redis fast path; см. `max-backend/docs/AUTH_REQUIREMENTS.md`.
- Защита `/auth/max/password`: Redis backoff/lockout + SlowAPI по IP.
- Очередь в PostgreSQL: **`FOR UPDATE SKIP LOCKED`**, Celery retry при сбоях MAX (`attachment.not.ready` и др.).
- Медиа: `POST /media/upload`, `storage/uploads`, группировка вложений в MAX (`media_delivery.py`).
- Фронт: cookie-сессия, `MediaAttachmentPicker`, валидация доставки, «История отправки» (журнал `broadcast_logs`); **сообщения** — карточки с действиями справа столбиком (≤480px — кнопки внизу в ряд); история — карточки ≤720px; шапка 2×2 + блок выхода/темы; футер NextCore.
- Продакшен: `GET /health/ready`, флаги `STARTUP_BROADCAST_ENABLED`, `AUTH_SESSION_PROBE_ENABLED` — см. `max-backend/.env.example`.

Старт разработки: корневой [`README.md`](../README.md).

Подробности: `max-backend/README.md`, `max-frontend/README.md`, `max-frontend/src/README.md`, `СВЕРКА_ЗАМЕЧАНИЙ_РЕВЬЮ.md`, `ПОЯСНИТЕЛЬНАЯ_ЗАПИСКА_К_ДИАГРАММАМ_C4.md`.

## Правила написания кода

Канонический документ: [`ПРАВИЛА_КОДА.md`](ПРАВИЛА_КОДА.md).

- Документировать архитектурные решения в `ЖУРНАЛ_РАЗРАБОТКИ.md`; контракты API — в README слоёв бэкенда/фронта.
- Auth, очередь, медиа — сверять с `max-backend/docs/AUTH_REQUIREMENTS.md` и тематическими `.md` в этом каталоге.
- Не дублировать устаревшие термины (`require_access_token`); актуально: `get_current_user`, `AUTH_REQUIRED`.
- Публикация: три remote; ngrok/cookie — см. `ngrok_инструкция.md`.

## Структура каталога

- `ДОРОЖНАЯ_КАРТА_MVP.md` — этапы MVP и статус.
- `ЖУРНАЛ_РАЗРАБОТКИ.md` — ключевые решения по итерациям.
- `ПОЯСНИТЕЛЬНАЯ_ЗАПИСКА_К_ДИАГРАММАМ_C4.md` — пояснение к C4.
- `ОЧЕРЕДЬ_ДОСТАВКИ_FOR_UPDATE_SKIP_LOCKED.md` — реляционная очередь.
- `МЕДИА_И_STORAGE.md` — загрузка и доставка медиа в MAX.
- `RETRY_ОЧЕРЕДИ_ДОСТАВКИ.md` — Celery retry/backoff.
- `ИСТОРИЯ_ОТПРАВКИ.md` — экран истории и `scope=history`.
- `ПРАВИЛА_КОДА.md` — свод правил разработки (бэкенд, фронт, Git).
- `СВЕРКА_ЗАМЕЧАНИЙ_РЕВЬЮ.md` — чеклист ревью.
- `ngrok_инструкция.md` — локальный mini app через ngrok (cookie, не Bearer в localStorage).
- `отчет_практика_текст_для_Word.md` — текст отчёта по практике.
- `диаграммы C4/` — PlantUML (context, container, component, class).
- `схемы БД/` — DBML и draw.io.

## Как открывать

- `.puml` — PlantUML (расширение IDE или `plantuml -tpng <file>`).
- `.drawio` — [diagrams.net](https://app.diagrams.net).
- `.dbml` — [dbdiagram.io](https://dbdiagram.io) или `dbml2sql`.
