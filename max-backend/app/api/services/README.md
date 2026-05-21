# Сервисы (бизнес-логика)

Use-case слой: без HTTP, с репозиториями и внешними клиентами.

## `AuthService` (`auth_service.py`)

| Метод | Назначение |
|-------|------------|
| `get_current_user(token)` | Decode JWT → denylist → Redis fast path → merge → иначе БД → кэш → `password_verified` → `set_current_user_id` |
| `_load_user_fast_path` | Redis или `get_by_id`, запись в кэш |
| `_rebuild_user_from_cache` | detached User: `set_committed_value` + `make_transient_to_detached` |
| `_ensure_user_is_active` | 403, если не прошёл пароль деканата |
| `authenticate_init_data` | HMAC initData, upsert User; JWT только при `password_verified` |
| `authenticate_with_password` | Guard → пароль → `password_verified` → JWT |
| `session_from_user` | DTO для `/me` |
| `revoke_access_token` | Logout: denylist `jti` + `password_verified=false` + сброс Redis-кэша |
| `_upsert_user_from_init_data` | Синхронизация профиля MAX в `users` |
| `_issue_token` | PyJWT access token |

Контекст запроса: `app/core/request_context.py`.

## `MessageService`

- `create` / `update` — текст и вложения (`MessageMediaLink`), проверка автора и media_assets.
- `format_history_display_text` — текст + имена файлов для колонки «Сообщение» в истории (`scope=history`).
- `delete` — только автор или admin (`is_admin_max_user_id`); снимает очередь и broadcast-ссылки.

## `ChatService`

- CRUD локального `chats`.
- `list_platform_bot_chats` — снимок MAX API + флаг «уже в каталоге».
- `sync_platform_chats_into_catalog` — создаёт недостающие строки для deliveries.

## `DeliveryService`

- `create_immediate_deliveries` / `create_scheduled_deliveries` — постановка в `DeliveryQueue`.
- `cancel_delivery_queue_item`, `get_delivery_queue_item`, `list_delivery_queue_page` (`scope=queue` — очередь; `scope=history` — `broadcast_logs` через `_broadcast_log_to_dto`).

## `MediaService`

- `upload` — валидация, поток на диск, запись `MediaAsset`.

## `BroadcastService`

- `broadcast_startup_message` — обход чатов MAX API, rate limit, лог попыток.

## Тесты

- `tests/test_jwt_token_service.py`
- `tests/test_password_attempt_guard.py`

Сверка auth-архитектуры: `docs/AUTH_REQUIREMENTS.md`.

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../../../документация/ПРАВИЛА_КОДА.md).

- Сервис не импортирует FastAPI; не возвращает `Response`/`HTTPException`.
- Бизнес-ошибки — доменные исключения с понятным `detail` (русский/английский как в API).
- `AuthService.get_current_user`: Redis → detached rebuild → `merge(load=False)` → БД; контекст `set_current_user_id`.
- Docstring на нетривиальных методах; новые use-case — тест в `tests/` при нетривиальной логике.
