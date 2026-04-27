# Дорожная карта разработки MVP

Документ отражает фактическое состояние текущего репозитория. В коде реализован минимальный runtime стартовой рассылки, а не полный командный бот с FSM и обработкой updates.

## Реализовано

- `MVP-00` ✅ — Создан Python-каркас `max-bot`, Dockerfile и `docker-compose.yml`.
- `MVP-01` ✅ — Поднят FastAPI/Uvicorn runtime с endpoint `/health`.
- `MVP-02` ✅ — Добавлен DI-контейнер Dishka для сборки настроек, MAX API client, PostgreSQL, Redis client, rate limiter, repository и сервиса.
- `MVP-03` ✅ — Реализован стартовый сценарий: при запуске приложение получает список чатов через MAX API и отправляет в каждый стартовое сообщение.
- `MVP-04` ✅ — Добавлен PostgreSQL-журнал попыток отправки (`broadcast_logs`) через SQLAlchemy async.
- `MVP-05` ✅ — Добавлены базовые структурированные логи, rate limiter и юнит-тест стартовой рассылки.
- `MVP-06` ✅ — Проект переведен на Poetry: `pyproject.toml`, `poetry.lock`, установка зависимостей в Docker через `poetry install`.
- `MVP-07` ✅ — Код разнесен по слоям `core`, `api`, `models`, `repositories`; добавлены ORM `Base`, repository interface/base repository и подключенный broadcast router.

## Следующие этапы

- `MVP-08` ⏳ — Добавить Alembic-миграции вместо runtime `ALTER TABLE`.
- `MVP-09` ⏳ — Добавить retry/backoff для временных ошибок MAX API.
- `MVP-10` ⏳ — Решить, нужен ли Redis в ближайшей функциональности; если нет, убрать его из runtime и DI.
- `MVP-11` ⏳ — Спроектировать и реализовать обработку входящих команд только после утверждения режима интеграции: webhook или long polling.
- `MVP-12` ⏳ — Расширить тесты на ошибки MAX API, пустой список чатов, запись в repository и HTTP endpoint `/broadcast/startup`.

## Контрольные точки

- Контрольная точка A: приложение стабильно стартует в Docker и отвечает на `/health`.
- Контрольная точка B: стартовая рассылка выполняется по чатам из MAX API и сохраняет результат в PostgreSQL.
- Контрольная точка C: поведение покрыто тестами и готово к расширению до интерактивного бота.
