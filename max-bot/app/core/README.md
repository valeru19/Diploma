# Ядро инфраструктуры (`core`)

## Назначение
`core` отвечает за “склейку” приложения: конфигурацию, DI, сессии БД и базовые абстракции.

## Файлы и их смысл

### `config.py`
- `Settings` читает env-переменные.
- Хранит настройки БД, Redis, MAX API, Celery, лимитов.

### `container.py`
- Описывает DI-граф (`Dishka`).
- Решает, как создавать репозитории, сервисы, клиентов и сессии.
- Передает зависимости в роутеры через `FromDishka`.

### `database.py`
- `get_session()` управляет транзакционным циклом:
  - `yield session`,
  - `commit` при успехе,
  - `rollback` при исключении.

### `db_helper.py`
- Инициализация `AsyncEngine` и `session_factory`.
- Используется API-слоем и worker-задачами.

### `base.py`
- Базовый ORM-класс с общими полями (`primary_key`, timestamps).

### `exceptions.py`
- Общие доменные исключения (например, `NotFoundException`).

## Пример передачи зависимостей
`message_router` не создает `MessageService` руками.  
`container.py` создает `MessageService` и подставляет его в роутер через DI.
