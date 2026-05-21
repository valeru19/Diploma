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

- Авторизация MAX Web App (`initData` + пароль деканата), JWT в **HttpOnly cookie** (MVP-16), отзыв через Redis (`jti`), logout в UI
- Очередь доставки в PostgreSQL, диспетчер **`FOR UPDATE SKIP LOCKED`**, Celery retry при сбоях MAX
- Медиа: `POST /media/upload`, несколько вложений; в MAX — группировка по типу ([`документация/МЕДИА_И_STORAGE.md`](документация/МЕДИА_И_STORAGE.md))
- Мониторинг: `GET /health/ready` (БД + Redis)
- Фронт: валидация `scheduled_at` и chat id; история отправки из `broadcast_logs`; тема UI — единственное использование `localStorage` (не JWT)

## Документация

- [Сверка замечаний ревью](документация/СВЕРКА_ЗАМЕЧАНИЙ_РЕВЬЮ.md)
- [Очередь доставки (SKIP LOCKED)](документация/ОЧЕРЕДЬ_ДОСТАВКИ_FOR_UPDATE_SKIP_LOCKED.md)
- [Медиа и storage](документация/МЕДИА_И_STORAGE.md)
- [Retry доставки](документация/RETRY_ОЧЕРЕДИ_ДОСТАВКИ.md)
- [История отправки (broadcast_logs)](документация/ИСТОРИЯ_ОТПРАВКИ.md)

## Правила написания кода

Полный свод: [`документация/ПРАВИЛА_КОДА.md`](документация/ПРАВИЛА_КОДА.md). Кратко по слоям — в `README.md` каталогов `max-backend/`, `max-frontend/`, `документация/` и подкаталогов `app/*`, `src/`.

- Монорепо локально, три GitLab-репозитория на публикацию; минимальные диффы, импорты только в начале файла.
- Бэкенд: тонкие роутеры, доменные исключения → `exception_handlers.py`, auth через `registry.py` + `get_current_user` + Redis.
- Фронт: JWT только в HttpOnly cookie; валидация и иконки медиа согласованы с API.

## Тесты (бэкенд)

```powershell
cd max-backend
poetry install
poetry run pytest -q   # 23 теста: tests/ (JWT, guard, auth cache, очередь, медиа, delivery)
```

## Git (три отдельных репозитория)

Локальный каталог — **монорепо для разработки**. На GitLab код лежит в трёх репозиториях (не пушить корень монорепо в `max-backend`):

| Remote | URL |
|--------|-----|
| `backend` | https://git.next-core.ru/project/bot-max-pstu/max-backend |
| `frontend` | https://git.next-core.ru/project/bot-max-pstu/max-frontend |
| `docs` | https://git.next-core.ru/project/kva/documentation |

Публикация после изменений (из корня монорепо):

```powershell
git subtree split -P max-backend -b split/backend
git subtree split -P max-frontend -b split/frontend
# документация: скопировать каталог «документация» в клон documentation.git и commit

cd .worktrees/backend-publish   # или свой клон max-backend
git fetch backend
git checkout -B release backend/master
git read-tree -u --reset split/backend
git commit -m "sync from monorepo"
git push backend release:master
```

Аналогично для фронта (`split/frontend` → `max-frontend`). Для `документация/` удобнее клон `documentation.git` и копирование файлов (из‑за кириллицы в пути `git subtree` на Windows может падать).
