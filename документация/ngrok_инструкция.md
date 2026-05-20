# Запуск mini app через ngrok и проверка авторизации

Этот документ — пошаговое руководство по локальному развёртыванию `max-backend` + `max-frontend` и публикации фронта через ngrok так, чтобы можно было открыть mini app внутри MAX и проверить полный поток авторизации.

## 0. Сценарий авторизации, который проверяем

1. Frontend (mini app) получает `window.WebApp.initData` — сырая строка от MAX.
2. Frontend отправляет её на backend: `POST /auth/max/init` с телом `{"init_data": "..."}`.
3. Backend валидирует подпись `hash` по алгоритму MAX ([dev.max.ru/docs/webapps/validation](https://dev.max.ru/docs/webapps/validation)) и проверяет `auth_date` (TTL).
4. Если подпись валидна, backend извлекает `user` из payload и находит/создаёт локального пользователя (`max_user_id`).
5. Если у пользователя ещё нет подтверждённого пароля деканата, backend отвечает `password_required: true`. Frontend показывает форму пароля и шлёт `POST /auth/max/password` с тем же `init_data` и паролем.
6. Backend выставляет JWT в **HttpOnly cookie** (`max_access_token`, path `/api`). JavaScript токен не читает и **не** пишет в `localStorage`. Браузер отправляет cookie автоматически (`withCredentials: true` в `api/client.ts`) на `/messages`, `/chats`, `/deliveries` и т.д.
7. Сессия проверяется через `GET /auth/max/me`; выход — `POST /auth/max/logout` (кнопка «Выйти» в шапке).

Эндпоинты `POST /auth/max/init` и `POST /auth/max/password` живут в `max-backend/app/api/routers/auth_router.py`. Защита остальных роутеров — `AUTH_REQUIRED` / `get_current_user` в `max-backend/app/main.py` (cookie или Bearer). Для Swagger: `POST /auth/max/token` → Authorize.

## 1. Проверка наличия ngrok

```powershell
Get-Command ngrok -ErrorAction SilentlyContinue
```

Если команда ничего не вернула — ngrok не установлен.

## 2. Установка ngrok на Windows

### Вариант A. winget (рекомендуется)

```powershell
winget install --id Ngrok.Ngrok -e --source winget
```

После установки **перезапустите PowerShell**, чтобы `PATH` подхватился.

### Вариант B. Chocolatey

```powershell
choco install ngrok -y
```

### Вариант C. Архив с сайта

1. Скачайте архив для Windows со страницы [https://ngrok.com/download](https://ngrok.com/download).
2. Распакуйте `ngrok.exe`, например, в `C:\Tools\ngrok\`.
3. Добавьте этот путь в системную переменную `PATH`.
4. Перезапустите PowerShell.

### Проверка установки

```powershell
ngrok version
```

Ожидается строка вида `ngrok version 3.x.x`.

## 3. Регистрация и authtoken

1. Создайте аккаунт на [https://dashboard.ngrok.com/signup](https://dashboard.ngrok.com/signup) (бесплатный план достаточен).
2. На странице [Your Authtoken](https://dashboard.ngrok.com/get-started/your-authtoken) скопируйте токен.
3. Привяжите токен к локальному ngrok:

```powershell
ngrok config add-authtoken <ВАШ_ТОКЕН>
```

Конфиг сохранится в `%USERPROFILE%\AppData\Local\ngrok\ngrok.yml`.

## 4. Подготовка backend

1. В `max-backend\.env` (создайте из `.env.example`, если ещё не сделали) проверьте обязательные ключи:

```env
MAX_TOKEN=<токен_вашего_бота_из_MAX>
DEAN_ACCESS_PASSWORD_SHA256=<sha256_hex_от_пароля_деканата>
JWT_SECRET=<длинный_случайный_секрет>
AUTH_MAX_INIT_DATA_TTL_SECONDS=3600
JWT_ACCESS_TOKEN_TTL_MINUTES=480
DATABASE_URL=postgresql+asyncpg://maxbot:maxbot@postgres:5432/maxbot
REDIS_URL=redis://redis:6379/0
CORS_ALLOW_ORIGINS=http://localhost:5173
AUTH_COOKIE_PATH=/api
# При тесте через ngrok (HTTPS) cookie Secure/SameSite подстраиваются автоматически
```

`DEAN_ACCESS_PASSWORD_SHA256` посчитайте так:

```powershell
$pwd = "ВашПарольДеканата"
[BitConverter]::ToString([System.Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($pwd))).Replace("-", "").ToLower()
```

2. Поднимите backend через Docker Compose:

```powershell
cd D:\Bots\MaxBotSending\max-backend
docker compose up --build
```

Дождитесь:
- `migrate` завершается с `exit code 0`;
- `bot-app` слушает `0.0.0.0:8000`;
- `bot-worker` и `bot-beat` подключились к Redis;
- `postgres healthy`.

3. Проверьте health-эндпоинт:

```powershell
curl http://localhost:8000/health
curl http://localhost:8000/health/ready
```

## 5. Подготовка frontend

В Vite-конфиге уже настроен прокси: запросы фронта на `/api/*` перенаправляются на `http://localhost:8000/*`. Это значит, что **достаточно одного ngrok-туннеля** на порт фронта.

```powershell
cd D:\Bots\MaxBotSending\max-frontend
npm install
npm run dev
```

Vite поднимется на `http://localhost:5173`. Проверьте, что прокси работает:

```powershell
curl http://localhost:5173/api/health
```

Должно вернуться `{"status":"ok"}`.

## 6. Запуск ngrok

В отдельном окне PowerShell:

```powershell
ngrok http 5173
```

В выводе появится строка вида:

```
Forwarding   https://<random>.ngrok-free.app -> http://localhost:5173
```

Скопируйте HTTPS-URL целиком (`https://<random>.ngrok-free.app`).

> Закрывать это окно нельзя — туннель живёт пока работает процесс ngrok. При перезапуске на бесплатном плане домен сменится.

## 7. Привязка URL к боту в кабинете MAX

1. Откройте [https://business.max.ru/self](https://business.max.ru/self).
2. Перейдите в нужную организацию → раздел **Чат-боты** → ваш бот.
3. Найдите раздел настройки mini app / web app у бота.
4. В поле URL мини-приложения вставьте полученный `https://<random>.ngrok-free.app`.
5. Сохраните изменения.

## 8. Проверка авторизации в MAX

1. В клиенте MAX откройте чат с ботом.
2. Запустите mini app кнопкой у бота (иконка / меню / `/start`).
3. Mini app загрузит SPA из ngrok-туннеля.
4. На странице авторизации:
   - Если внутри MAX `window.WebApp.initData` найден, поле заполнится автоматически. Нажмите **Продолжить**.
   - Frontend вызовет `POST /api/auth/max/init` — backend проверит подпись и вернёт `password_required: true` для первого входа.
5. Введите пароль доступа деканата (тот, от которого считали SHA-256) и нажмите **Подтвердить**.
6. После успешной проверки бэкенд выставит HttpOnly cookie; фронт вызовет `GET /auth/max/me` и перенаправит на `/messages`.
7. Перейдите на «Сообщения», «Беседы», «Очередь доставки» — запросы идут с cookie через `/api/*` → backend (прокси Vite нормализует `Set-Cookie` для HTTPS, см. `vite.config.ts`).

## 9. Диагностика

| Симптом | Причина и что проверить |
|---------|--------------------------|
| `POST /auth/max/init -> 401 Invalid MAX initData` | `initData` пустой или подпись не сходится. Проверьте, что MAX-клиент действительно запустил mini app у бота, а не открыт в браузере. Проверьте, что `MAX_TOKEN` в `.env` принадлежит **тому же** боту, к которому привязан URL mini app. |
| `POST /auth/max/init -> 422 string_too_short` | В тело попала пустая строка. Mini app открыт вне MAX. Откройте mini app внутри клиента. |
| `POST /auth/max/password -> 401 Invalid access password` | Хэш SHA-256 от введённого пароля не совпал с `DEAN_ACCESS_PASSWORD_SHA256`. Перепроверьте, что в `.env` лежит **хэш**, а в форму вводится **исходный пароль**. |
| ngrok показывает интерстициал «You are about to visit...» | Это поведение бесплатного плана при первом заходе. Внутри MAX-клиента после первого подтверждения интерстициал больше не повторяется. |
| Vite ругается на хост ngrok | В `vite.config.ts` уже стоит `server.allowedHosts = true`, перезапустите `npm run dev`. |
| Запросы к `/api/*` падают по сети | Проверьте, что бэк действительно поднят на `http://localhost:8000` и `curl http://localhost:5173/api/health` отвечает `{"status":"ok"}`. |

## 10. Остановка и повторный запуск

- `Ctrl+C` в окне ngrok — закрывает туннель.
- `Ctrl+C` в окне `npm run dev` — останавливает фронт.
- `docker compose down` в `max-backend\` — останавливает backend.

При следующем запуске на бесплатном плане домен ngrok будет другим — снова обновите URL в кабинете MAX.

## 11. Когда понадобится платный план или продакшн-деплой

- Если нужен **стабильный домен** (без замены при перезапуске) — на бесплатном плане ngrok даёт зарезервировать один домен.
- Когда mini app станет рабочей — фронт стоит задеплоить как статические файлы (например, через Vercel/Netlify/любой статический хостинг с HTTPS), а backend поднять на серверной площадке. Тогда ngrok будет не нужен.
