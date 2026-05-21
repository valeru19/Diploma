# Роутеры (HTTP-слой)

Роутер принимает HTTP, валидирует DTO и вызывает сервис. Исключения обрабатывает `app/api/exception_handlers.py`.

## Маршрутизация (`registry.py` + `main.py`)

| Группа | Защита |
|--------|--------|
| `auth_router` | Публично: `init`, `password`, `token`, `session-probe`. `me` и `logout` — с токеном (cookie/Bearer) |
| `health_router` | Без авторизации |
| `messages`, `chats`, `deliveries`, `media`, `broadcast` | `dependencies=AUTH_REQUIRED` → `get_current_user` |

Токен: HttpOnly cookie (mini app) или `Authorization: Bearer` (Swagger после `POST /auth/max/token`).

## `auth_router.py` (тег Authentication)

| Метод | Путь | Назначение |
|-------|------|------------|
| POST | `/auth/max/token` | **Login** — JWT в теле для Swagger Authorize; опционально Set-Cookie |
| POST | `/auth/max/init` | Проверка initData; cookie, если пароль уже был принят |
| POST | `/auth/max/password` | Пароль деканата → cookie; rate limit + guard |
| GET | `/auth/max/me` | Текущая сессия (`CURRENT_USER_DEPENDENCY`) |
| POST | `/auth/max/logout` | Denylist `jti` + очистка cookie (204) |
| GET | `/auth/max/session-probe` | Отладка cookie (только `AUTH_SESSION_PROBE_ENABLED`) |

## `message_router.py`

| Метод | Путь | Назначение |
|-------|------|------------|
| POST | `/messages` | Создать Message (текст и/или `media_asset_ids`) |
| GET | `/messages` | Список каталога |
| GET | `/messages/{id}` | Одна Message |
| PATCH | `/messages/{id}` | Обновить текст/вложения |
| DELETE | `/messages/{id}` | Удалить (автор или admin по `current_user`) |

## `chat_router.py`

| Метод | Путь | Назначение |
|-------|------|------------|
| POST | `/chats` | Создать локальный Chat |
| GET | `/chats` | Каталог чатов в БД |
| GET | `/chats/from-max-platform` | Беседы MAX, где есть бот |
| POST | `/chats/sync-from-max-platform` | Импорт недостающих чатов в БД |
| GET | `/chats/{id}` | Один Chat |
| PATCH | `/chats/{id}` | `title`, `is_active` |
| DELETE | `/chats/{id}` | Удалить Chat и связанную очередь |

## `delivery_router.py`

| Метод | Путь | Назначение |
|-------|------|------------|
| POST | `/deliveries/send-now` | Поставить в очередь немедленно |
| POST | `/deliveries/schedule` | Запланировать (`scheduled_at`) |
| POST | `/deliveries/{id}/cancel` | Отменить элемент очереди |
| GET | `/deliveries/{id}` | Статус элемента |
| GET | `/deliveries` | Очередь (`scope=queue`) или журнал `broadcast_logs` (`scope=history`) |

## `media_router.py`

| Метод | Путь | Назначение |
|-------|------|------------|
| POST | `/media/upload` | Файл → `media_asset_id` для Message |

## `broadcast_router.py`

| Метод | Путь | Назначение |
|-------|------|------------|
| POST | `/broadcast/startup` | Ручной запуск стартовой рассылки |

## `health_router.py`

| Метод | Путь | Назначение |
|-------|------|------------|
| GET | `/health` | Liveness |
| GET | `/health/ready` | Readiness (PostgreSQL + Redis) |

Подробная сверка требований: `docs/AUTH_REQUIREMENTS.md`.

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../../../документация/ПРАВИЛА_КОДА.md).

- Новые защищённые роуты — только через `protected_router` в `registry.py` с `AUTH_REQUIRED`.
- В файле роутера: `DishkaRoute`, `FromDishka`, DTO in/out; **без** `HTTPException` и без `try/except` (кроме `health_router`).
- Текущий пользователь: `CURRENT_USER_DEPENDENCY` или неявно через `AUTH_REQUIRED` на роутере.
- Публичные auth-ручки — в `auth_router`; Swagger login — `POST /auth/max/token`.
- Таблицы маршрутов в этом README обновлять при добавлении эндпоинтов.
