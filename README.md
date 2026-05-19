# MAX Broadcast (монорепозиторий)

Рассылочный бот деканата ПНИПУ для [MAX Messenger](https://max.ru): каталог сообщений, очередь доставки в беседы, мини-приложение для сотрудников.

**Разработка:** ООО «Нексткор» (NextCore) — в UI мини-приложения: «При поддержке NextCore».

## Состав репозитория

| Каталог | Описание |
|---------|----------|
| [`max-backend/`](max-backend/README.md) | FastAPI, PostgreSQL, Redis, Celery worker/beat, MAX API |
| [`max-frontend/`](max-frontend/README.md) | Vite + React mini app (HttpOnly cookie, без JWT в localStorage) |
| [`документация/`](документация/README.md) | C4, БД, очередь, медиа, retry, журнал разработки |

Каталог `max-bot/` — устаревший, в `.gitignore`.

## Быстрый старт

```powershell
# 1. Бэкенд
cd max-backend
copy .env.example .env
# заполнить MAX_TOKEN, JWT_SECRET, DEAN_ACCESS_PASSWORD_SHA256
docker compose up --build

# 2. Фронт (другой терминал)
cd max-frontend
npm install
npm run dev
```

- API: `http://localhost:8000` (через Docker)
- Mini app (dev): `http://localhost:5173` → прокси `/api` на бэкенд
- В `.env` бэкенда: `CORS_ALLOW_ORIGINS=http://localhost:5173`, `AUTH_COOKIE_PATH=/api`

После изменений моделей: `docker compose run --rm migrate` или `poetry run alembic upgrade head`.

## Ключевые возможности

- Авторизация MAX Web App (`initData` + пароль деканата), JWT в **HttpOnly cookie**, отзыв через Redis (`jti`)
- Очередь доставки в PostgreSQL, диспетчер **`FOR UPDATE SKIP LOCKED`**, Celery retry при сбоях MAX
- Медиа: `POST /media/upload`, несколько вложений в каталоге; в MAX — группировка по типу (см. [`документация/МЕДИА_И_STORAGE.md`](документация/МЕДИА_И_STORAGE.md))
- Фронт: валидация `scheduled_at` и chat id (согласовано с Pydantic на бэке)

## Документация

- [Сверка замечаний ревью](документация/СВЕРКА_ЗАМЕЧАНИЙ_РЕВЬЮ.md)
- [Очередь доставки (SKIP LOCKED)](документация/ОЧЕРЕДЬ_ДОСТАВКИ_FOR_UPDATE_SKIP_LOCKED.md)
- [Медиа и storage](документация/МЕДИА_И_STORAGE.md)
- [Retry доставки](документация/RETRY_ОЧЕРЕДИ_ДОСТАВКИ.md)

## Тесты (бэкенд)

```powershell
cd max-backend
poetry install
poetry run pytest -q
```

## Git

Ветка `master` может расходиться с историей «только backend в корне» на `origin`. Актуальный монорепозиторий выкладывайте в согласованную ветку (`monorepo-full` или после merge в `master`).
