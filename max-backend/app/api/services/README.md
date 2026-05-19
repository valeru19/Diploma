# Сервисы (бизнес-логика)

## Назначение
Сервисы реализуют use-case логику приложения.  
Они не знают про HTTP-детали, но знают:
- какие проверки нужны;
- какие сущности создавать/обновлять;
- в какой последовательности вызвать репозитории/клиенты.

## Сервисы и их роль

### `BroadcastService`
- `broadcast_startup_message(text)`:
  1) получает список чатов из MAX API;  
  2) извлекает корректный `chat_id`;  
  3) по каждому чату вызывает `broadcast_to_chat`;  
  4) собирает суммарный результат.
- `broadcast_to_chat(...)`:
  1) ждет слот rate limiter;  
  2) отправляет сообщение;  
  3) пишет результат попытки в `BroadcastLog`.

### `MessageService`
- `create`:
  1) если передан `author_primary_key`, проверяет существование `User`;  
  2) создает Message;  
  3) возвращает DTO.
- `delete`:
  1) проверяет, есть ли ссылки в `DeliveryQueue`;  
  2) если есть — блокирует удаление;  
  3) иначе удаляет Message.

### `ChatService`
- Базовый CRUD локального реестра чатов.
- Ключевая бизнес-роль: хранит соответствие внутреннего ID и внешнего `max_chat_id`.

### `AuthService`
- `authenticate_init_data` — проверка `initData`, upsert `User`; при `password_verified` — JWT.
- `authenticate_with_password` — guard (backoff/lockout) → проверка пароля → сброс счётчиков → JWT.
- `revoke_access_token` — logout: `jti` в Redis denylist.

### `DeliveryService`
- `send_now` — частный случай `schedule` с `scheduled_at = now`.
- `schedule`:
  1) нормализует время к UTC;  
  2) валидирует существование Message;  
  3) обеспечивает наличие чатов в БД;  
  4) идемпотентно создает записи очереди (без дублей);  
  5) возвращает IDs элементов очереди.
- `cancel/get_status/list_queue` — управление и мониторинг очереди.

## Тесты auth (каталог `tests/`)

- `tests/test_jwt_token_service.py` — PyJWT: выпуск, «токен из будущего», `aud`, leeway.
- `tests/test_password_attempt_guard.py` — lockout, backoff, сброс при успехе.

Запуск: `poetry run pytest tests/test_jwt_token_service.py tests/test_password_attempt_guard.py -q`

## Что сервисы передают между слоями
- Из роутеров: входные данные (ID, DTO-поля).
- В репозитории: параметры для ORM-операций.
- Назад в роутеры: DTO/исключения use-case.
