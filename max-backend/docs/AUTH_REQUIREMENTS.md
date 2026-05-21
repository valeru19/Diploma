# Сверка требований: авторизация API

Сравнение с эталоном (FastAPI + dishka + Redis fast path) и фактической реализацией MAX Broadcast Bot.

## Выполнено

| # | Требование | Реализация |
|---|------------|------------|
| 1 | `HTTPBearer`, `AUTH_BEARER`, `AUTH_CREDENTIALS_DEPENDENCY` | `app/api/dependencies/auth.py` |
| 2 | `get_current_user` → `request.state.dishka_container` → `AuthService` | `app/api/dependencies/auth.py` |
| 3 | JWT decode + denylist `jti` | `AuthService.get_current_user` + `JwtTokenService` (PyJWT) |
| 4 | Redis fast path + `merge(user, load=False)` | `AuthUserCacheRepository` + `_load_user_fast_path` |
| 5 | Fallback PostgreSQL + запись в кэш | `get_by_id` + `set_from_user_fields` |
| 6 | Проверка «активности» пользователя | `_ensure_user_is_active` (`password_verified`) |
| 7 | `set_current_user_id` в контекст запроса | `app/core/request_context.py`, вызов в `get_current_user` |
| 8 | `CURRENT_USER_DEPENDENCY`, `AUTH_REQUIRED` | `app/api/routers/dependencies.py` |
| 9 | Защита роутеров в `main.py` | `dependencies=AUTH_REQUIRED` на messages/chats/deliveries/media/broadcast |
| 10 | `/me` с `CURRENT_USER_DEPENDENCY` | `GET /auth/max/me` |
| 11 | Swagger: login + Authorize | `POST /auth/max/token` (summary «Login»), `configure_openapi_bearer_security` |
| 12 | HttpOnly cookie для mini app | `_extract_access_token` (cookie приоритетнее Bearer) |
| 13 | Без ролевых зависимостей (пока) | `platform_admin_required` и аналоги **не** добавлены (по договорённости) |
| 14 | После logout — повторный вход с паролем | `revoke_access_token`: denylist + `password_verified=false` + сброс Redis-кэша |

## Частично / отличия от эталона

| Требование эталона | У нас |
|--------------------|--------|
| Библиотека **python-jose** | **PyJWT** — тот же смысл (HS256, exp, iss, aud) |
| В JWT `sub` = email | `sub` = **users.primary_key** (id пользователя в нашей БД) |
| Поиск в БД через `find_by_field` по email | `get_by_id` по `sub` из токена |
| `_rebuild_user_from_cache` с `set_committed_value` / `make_transient_to_detached` | Реализовано в `auth_service._rebuild_user_from_cache` |
| `get_current_user(credentials=AUTH_CREDENTIALS_DEPENDENCY)` | `AUTH_BEARER_OPTIONAL` + cookie — иначе mini app без заголовка Authorization не работает |
| Проверка `is_active` | Поле **`password_verified`** (логин MAX + пароль деканата) |

## Не выполнено (намеренно или позже)

| Требование | Статус |
|------------|--------|
| `PLATFORM_ADMIN_DEPENDENCY`, `current_user_or_platform_admin_required` | Не делали — «пока без прав» |
| Путь `/api/v1/token` как в Tender Analyzer | У нас `POST /auth/max/token` (домен MAX) |
| Отдельный роутер с именем `login` | Эквивалент: `POST /auth/max/token`, operation_id `auth_login_token` |

## Модули проверки пользователя

1. **Декларативно:** `app/api/routers/dependencies.py` — `CURRENT_USER_DEPENDENCY`, `AUTH_REQUIRED`.
2. **Мост:** `app/api/dependencies/auth.py` — `get_current_user`.
3. **Логика:** `app/api/services/auth_service.py` — `get_current_user(token)`.
4. **Кэш:** `app/repositories/auth_user_cache_repository.py`.

## Swagger

1. `POST /auth/max/token` — тело: `init_data`, `password` → `access_token`.
2. **Authorize** → вставить токен без префикса `Bearer`.
3. Вызвать защищённый метод (например `GET /auth/max/me`).
