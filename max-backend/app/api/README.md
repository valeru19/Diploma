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
- **Auth** — `initData`, пароль деканата, JWT, logout (`auth_router`).
- **Broadcast** — ручной запуск стартовой рассылки.
- **Message** — CRUD контента сообщений.
- **Chat** — CRUD локальных чатов.
- **Delivery** — постановка в очередь, отмена, статус, список.

## Авторизация запросов

- Публично: `/auth/max/*`, `/health`.
- Остальное: глобальная зависимость `require_access_token` в `main.py` (Bearer JWT + проверка denylist).

## Rate limiting

- `rate_limiter.py` — SlowAPI по IP (Redis).
- На `POST /auth/max/password` дополнительно `AUTH_PASSWORD_IP_RATE_LIMIT`.
- Перебор пароля по пользователю — `PasswordAttemptGuard` в `AuthService` (не SlowAPI).

## Пример (кратко)
- `POST /messages` -> получаем `message_primary_key`.
- `POST /deliveries/send-now` с этим ключом -> создаются записи `DeliveryQueue`.
- `GET /deliveries/{id}` -> смотрим статус доставки.
