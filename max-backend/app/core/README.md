# Ядро инфраструктуры (`core`)

## Назначение
`core` отвечает за “склейку” приложения: конфигурацию, DI, сессии БД и базовые абстракции.

## Файлы и их смысл

### `config.py`
- `Settings` читает env-переменные (см. `.env.example`).
- Группы: MAX API, БД, Redis, Celery, SlowAPI, JWT, лимиты пароля деканата, CORS.

### `jwt_token_service.py`
- Выпуск и проверка access JWT через **PyJWT** (HS256).
- Claims: `sub`, `max_user_id`, `iat`, `nbf`, `exp`, `iss`, `aud`, `jti`.
- `JWT_LEEWAY_SECONDS` — допуск рассинхрона часов.

### `token_revocation_store.py`
- Denylist отозванных `jti` в Redis (`jwt:revoked:{jti}`), TTL до `exp`.

### `password_attempt_guard.py`
- Backoff и lockout для `POST /auth/max/password` по SHA-256(`max_user_id`).
- Только Redis; статус `User` в БД не блокируется.

### `auth_cookies.py`
- `set_auth_cookie` / `clear_auth_cookie` — HttpOnly JWT; Secure/SameSite для HTTPS/ngrok.

### `request_context.py`
- `set_current_user_id` / `get_current_user_id` — contextvars после успешного `get_current_user`.

### `openapi_security.py`
- Схема BearerAuth и замки на защищённых путях в OpenAPI (Swagger Authorize).

### `security.py`
- Валидация подписи MAX Web App `initData` (HMAC по алгоритму MAX).
- Сравнение SHA-256 пароля деканата с `DEAN_ACCESS_PASSWORD_SHA256`.

### `container.py`
- Описывает DI-граф (`Dishka`).
- Scope.APP: `Settings`, Redis, `JwtTokenService`, `TokenRevocationStore`, `PasswordAttemptGuard`, `MaxApiClient`, …
- Scope.REQUEST: сессия БД, репозитории, сервисы use-case.
- Передаёт зависимости в роутеры через `FromDishka` / `@inject`.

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

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../../документация/ПРАВИЛА_КОДА.md).

- `exceptions.py` — доменные типы для `exception_handlers.py`; не дублировать HTTP-коды в сервисах.
- JWT/cookie/revocation — в `jwt_token_service.py`, `auth_cookies.py`, `token_revocation_store.py`.
- `get_current_user` в API зависит от `AuthService` через Dishka, не наоборот.
- OpenAPI security — `openapi_security.py`; настройки — только через `Settings` / `.env.example`.
