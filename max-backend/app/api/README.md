# Слой `api`

## Назначение
Директория `api` — это входная точка приложения для HTTP-клиентов (Swagger, фронт, интеграции).  
Здесь определено:
- какие запросы поддерживаются;
- в каком формате принимаются/возвращаются данные;
- как HTTP-ошибки связываются с доменными ошибками.

## Состав
- `dto` — Pydantic-схемы запроса/ответа.
- `routers` — FastAPI-эндпоинты.
- `services` — бизнес-логика use-case.
- `rate_limiter.py` — настройка лимитов вызовов API.

## Жизненный цикл запроса
1. Роутер получает HTTP-запрос.
2. FastAPI валидирует payload по DTO.
3. Роутер вызывает метод сервиса.
4. Сервис работает с репозиториями/внешними клиентами.
5. Результат возвращается как DTO.
6. Если в сервисе ошибка — роутер преобразует ее в HTTP-статус.

## Основные домены API
- **Auth** — `initData`, пароль деканата, HttpOnly cookie, logout (`auth_router`).
- **Media** — `POST /media/upload` → `media_asset_id` для сообщений.
- **Message** — CRUD (текст и/или `media_asset_ids[]`).
- **Chat** — CRUD локальных чатов.
- **Delivery** — постановка в очередь, отмена, статус, список (`scope=queue|history`).
- **Broadcast** — ручной запуск стартовой рассылки.

## Авторизация запросов

- Публично: `/auth/max/*` (кроме `/me`), `/health`, `/health/ready`.
- Остальное: `require_access_token` в `main.py` — JWT из **HttpOnly cookie** (приоритет) или Bearer + denylist `jti`.

## Rate limiting

- `rate_limiter.py` — SlowAPI по IP (Redis).
- На `POST /auth/max/password` дополнительно `AUTH_PASSWORD_IP_RATE_LIMIT`.
- Перебор пароля по пользователю — `PasswordAttemptGuard` в `AuthService` (не SlowAPI).

## Пример (кратко)
- `POST /messages` -> получаем `message_primary_key`.
- `POST /deliveries/send-now` с этим ключом -> создаются записи `DeliveryQueue`.
- `GET /deliveries/{id}` -> смотрим статус доставки.
