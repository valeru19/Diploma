# Documentation — bot-max-pstu

Документация проекта рассылочного бота для деканата ПНИПУ на платформе MAX.

## Код приложения в этом репозитории

Исходники актуальной версии лежат в корне монорепозитория:

- `max-backend/` — FastAPI, Celery, PostgreSQL, Redis (см. `README.md` внутри каталога).
- `max-frontend/` — Vite + React mini app (см. `README.md` внутри каталога): навигация «Сообщения / Беседы / Очередь доставки сообщений», тёмная тема; отдельной страницы ручной стартовой рассылки в клиенте нет (соответствующий REST остаётся на бэкенде).

Каталог `max-bot/` считается устаревшим и удалён в пользу `max-backend/`.

## Актуальные возможности (кратко)

- REST API для сообщений, бесед, очереди доставки и стартовой рассылки.
- Авторизация MAX Mini App: `initData`, пароль деканата, **JWT (PyJWT)** с отзывом через Redis.
- Защита от перебора пароля на `/auth/max/password` (Redis backoff/lockout + SlowAPI по IP).
- Очередь доставки в PostgreSQL: диспетчер worker с **`FOR UPDATE SKIP LOCKED`**; retry при сбоях MAX API.
- Медиа: `POST /media/upload`, локальный `storage/uploads`, отправка text+media в MAX.
- Фронтенд: HttpOnly cookie, медиа (несколько файлов), «История отправки», футер NextCore.

Старт монорепозитория: корневой [`README.md`](../README.md).

Подробности — в `max-backend/README.md`, `max-frontend/README.md`, `max-frontend/src/README.md`, `ПОЯСНИТЕЛЬНАЯ_ЗАПИСКА_К_ДИАГРАММАМ_C4.md`, `СВЕРКА_ЗАМЕЧАНИЙ_РЕВЬЮ.md`.

## Структура

- `ДОРОЖНАЯ_КАРТА_MVP.md` — дорожная карта MVP и приоритеты этапов.
- `ЖУРНАЛ_РАЗРАБОТКИ.md` — журнал ключевых решений и хода работ.
- `ПОЯСНИТЕЛЬНАЯ_ЗАПИСКА_К_ДИАГРАММАМ_C4.md` — пояснительная записка к C4-моделям (синхронизирована с `max-backend`).
- `ОЧЕРЕДЬ_ДОСТАВКИ_FOR_UPDATE_SKIP_LOCKED.md` — реляционная очередь, гонка диспетчера, решение через PostgreSQL.
- `МЕДИА_И_STORAGE.md` — загрузка фото/видео, `MediaAsset`, `POST /media/upload`.
- `RETRY_ОЧЕРЕДИ_ДОСТАВКИ.md` — Celery retry/backoff/jitter для ошибок MAX API.
- `СВЕРКА_ЗАМЕЧАНИЙ_РЕВЬЮ.md` — чеклист замечаний ревью (бэк/фронт) и статус закрытия.
- `отчет_практика_текст_для_Word.md` — текст отчёта по практике.
- `ngrok_инструкция.md` — инструкция по локальному тестированию mini app через ngrok.
- `диаграммы C4/` — диаграммы C4 в формате PlantUML (`context-diagram`, `container-diagram`, `component-diagram`, `class-diagram`) и набор `lib/` со спрайтами/макросами C4.
- `схемы БД/` — модель БД в формате DBML (`max-bot-database.dbml`) и редактируемая схема для draw.io (`max-bot-database.drawio`).

## Связанные репозитории

- Backend (FastAPI + Celery + PostgreSQL): <https://git.next-core.ru/project/bot-max-pstu/max-backend>
- Frontend (Vite + React + TypeScript mini app): <https://git.next-core.ru/project/bot-max-pstu/max-frontend>

## Git: монорепозиторий и ветка `monorepo-full`

Код `max-backend/` и `max-frontend/` вместе с каталогом `документация/` ведётся в общем рабочем дереве (монорепозиторий). Удалённый `origin` того же URL исторически содержит только корень бэкенда (`app/`, `alembic/` в корне), поэтому прямой `git push` в `master` без слияния может быть недоступен.

Актуальное состояние монорепозитория выкладывается в ветку **`monorepo-full`** на `origin`. Чтобы обновить `master` на сервере, нужно либо включить force push в настройках проекта и выполнить слияние с учётом разной структуры каталогов, либо смержить `monorepo-full` через merge request и вручную разрешить конфликты путей (`app/` в корне vs `max-backend/app/`).

## Как открывать

- `.puml` — PlantUML, рендерится через расширение PlantUML в VS Code/IntelliJ либо `plantuml -tpng <file>`.
- `.drawio` — открывается в [diagrams.net](https://app.diagrams.net) или в расширении Draw.io Integration в VS Code.
- `.dbml` — открывается в [dbdiagram.io](https://dbdiagram.io) или конвертируется в SQL/PostgreSQL через `dbml2sql`.
