# MAX Broadcast Bot

API-управляемый бот для MAX Messenger с поддержкой:
- немедленной отправки сообщений;
- отложенной отправки по времени;
- очереди доставки и фонового worker-процесса.

## Что реализовано

- `FastAPI` + `Dishka` для Web API и dependency injection.
- `PostgreSQL` + `SQLAlchemy` для хранения сущностей и состояния доставки.
- `Alembic` для версионируемых миграций схемы БД.
- `Redis` + `Celery` (`worker` + `beat`) для фоновой обработки очереди.
- `slowapi` (Fixed Window) для защиты API-эндпоинтов от перегрузки.
- опциональный `long polling` раннер для входящих событий MAX.

## Доменные сущности

- `User` — инициатор задач рассылки.
- `Chat` — беседа MAX (`max_chat_id`).
- `Message` — текст и опциональный `media_payload` (под будущие фото/медиа).
- `DeliveryQueue` — задача доставки в конкретную беседу:
  - `scheduled_at`, `delivered_at`,
  - `status` (`pending/queued/processing/sent/failed/cancelled`),
  - `attempts`, `last_error`.
- `BroadcastLog` — журнал попыток отправки.

## API

- `POST /auth/max/init` — проверка `initData` mini app и шаг "нужен ли пароль".
- `POST /auth/max/password` — одноразовое подтверждение паролем деканата с выдачей JWT.
- `POST /broadcast/startup` — ручной запуск стартовой рассылки.
- `POST /deliveries/send-now` — отправка "сейчас".
- `POST /deliveries/schedule` — отложенная отправка.
- `POST /deliveries/{queue_item_primary_key}/cancel` — отмена задачи.
- `GET /deliveries/{queue_item_primary_key}` — статус задачи.
- `GET /health` — health-check.

Все API-эндпоинты, кроме `/auth/max/*` и `/health`, требуют `Authorization: Bearer <access_token>`.

## Очередь и воркер

- `Celery Beat` периодически запускает `dispatch_due_delivery_queue_items`.
- Диспетчер выбирает из БД задачи `pending` с `scheduled_at <= now`.
- Для каждой задачи отправляется `send_delivery_queue_item`.
- Worker обновляет статус задачи и пишет ошибку/время доставки.

Файлы:
- `app/worker/celery_app.py`
- `app/worker/tasks.py`

## Rate Limit API (SlowAPI)

Используется стратегия `Fixed Window` с Redis backend.

Настройки:
- `API_RATE_LIMIT_READ` (по умолчанию `120/minute`)
- `API_RATE_LIMIT_WRITE` (по умолчанию `30/minute`)

## Long Polling

Long polling подключается флагом:
- `MAX_LONG_POLLING_ENABLED=true`

Реализация:
- `app/bot/long_polling.py`

## Конфигурация

Основные переменные окружения:
- `MAX_TOKEN`
- `MAX_API_BASE_URL`
- `MAX_REQUEST_TIMEOUT`
- `MAX_BROADCAST_RPS`
- `MAX_LONG_POLLING_ENABLED`
- `API_RATE_LIMIT_READ`
- `API_RATE_LIMIT_WRITE`
- `CELERY_QUEUE_POLL_INTERVAL_SEC`
- `CELERY_DISPATCH_BATCH_SIZE`
- `REDIS_URL`
- `DATABASE_URL`
- `AUTH_MAX_INIT_DATA_TTL_SECONDS`
- `DEAN_ACCESS_PASSWORD_SHA256`
- `JWT_SECRET`
- `JWT_ACCESS_TOKEN_TTL_MINUTES`
- `CORS_ALLOW_ORIGINS`

См. полный пример в `.env.example`.

## Фронтенд (мини-приложение)

Клиент мини-приложения вынесен в отдельный проект `max-frontend` (Vite + React + TypeScript). По умолчанию dev-сервер фронта поднимается на `http://localhost:5173` и обращается к этому backend по `http://localhost:8000`. Не забудьте в `.env` бэкенда указать URL фронта в `CORS_ALLOW_ORIGINS`.

## Миграции БД

Источник схемы: ORM-модели в `app/models/*`.

Перед первым запуском приложения примените миграции:

```powershell
poetry run alembic upgrade head
```

Создание новой миграции после изменения моделей:

```powershell
poetry run alembic revision --autogenerate -m "describe_change"
```

Рекомендуемый цикл изменений схемы:

1. Изменить ORM-модели в `app/models/*`.
2. Сгенерировать миграцию через `--autogenerate`.
3. Проверить и при необходимости поправить файл в `alembic/versions/*`.
4. Применить: `poetry run alembic upgrade head`.

## Запуск

1. Скопируйте `.env.example` в `.env` и заполните переменные.
2. Установите зависимости:

```powershell
poetry install
```

3. Поднимите контейнеры:

```powershell
docker compose up --build
```

Сервисы:
- `bot-app` — FastAPI API;
- `bot-worker` — Celery worker;
- `bot-beat` — Celery beat;
- `redis`, `postgres`.

## Тесты

```powershell
poetry run pytest -q
```
