# MAX Broadcast Bot

Минимальный архитектурный каркас бота для MAX Messenger.

Текущий функционал намеренно узкий: при старте приложение получает список бесед, куда добавлен бот, и отправляет в них одно стартовое сообщение.

## Состав каркаса

- `FastAPI` — runtime приложения и `/health` endpoint.
- `Dishka` — DI-контейнер для сборки инфраструктуры и use-case.
- `httpx` — адаптер запросов к MAX Platform API.
- `PostgreSQL + SQLAlchemy` — журнал попыток отправки сообщений.
- `Redis` — инфраструктурная нода, оставленная в стеке под будущие фоновые/кэш-сценарии.
- `Pydantic` — DTO результата отправки.
- `Poetry` — управление зависимостями и lock-файл.

## Структура

- `app/main.py` — точка входа FastAPI, startup lifecycle и `/health`.
- `app/core/` — конфигурация, DI, ORM base, database helper и общие исключения.
- `app/api/` — DTO, service-слой и router для ручного запуска рассылки.
- `app/bot/client.py` — HTTP-клиент MAX Platform API.
- `app/models/` — SQLAlchemy ORM-модели.
- `app/repositories/` — интерфейс, базовый repository и repository журнала отправок.
- `tests/` — автотест стартовой рассылки.

## Запуск

1. Скопируйте `.env.example` в `.env` и заполните `MAX_TOKEN`.
2. Установите зависимости для локальной разработки:

```powershell
poetry install
```

3. Поднимите контейнеры:

```powershell
docker compose up --build
```

При успешном старте в логах появится `startup_broadcast_completed`.

## Проверка

```powershell
poetry run pytest -q
```
