# MAX Broadcast Mini App (frontend)

Vite + React + TypeScript клиент для backend `max-backend`. Запускается внутри MAX Mini App (через `window.WebApp.initData`) или в обычном браузере (для отладки, при ручном вводе initData).

## Зависимости

- Node.js 20+
- npm 10+

## Установка

```powershell
npm install
```

## Конфигурация

Скопируйте `.env.example` в `.env`.

- В **режиме разработки** по умолчанию `VITE_API_BASE_URL=/api`: запросы идут на тот же origin, а `vite.config.ts` проксирует `/api` на бэкенд (см. `server.proxy`).
- Для **сборки без прокси** укажите полный URL API, например `VITE_API_BASE_URL=https://api.example.com`.

## Запуск в режиме разработки

```powershell
npm run dev
```

По умолчанию приложение на `http://localhost:5173`. Бэкенд — `http://localhost:8000` (или `docker compose` из `max-backend`). В `.env` бэкенда в `CORS_ALLOW_ORIGINS` должен быть указан origin фронта (например `http://localhost:5173`).

## Сборка для прод

```powershell
npm run build
npm run preview
```

После сборки статика в `dist/`. Деплой на статический хостинг с HTTPS; URL задаётся в кабинете MAX как адрес мини-приложения.

## Структура

```
src/
  api/          HTTP-клиент (axios): auth, messages, chats, deliveries, broadcast
  auth/         AuthContext (JWT в localStorage), RequireAuth, maxWebApp (initData)
  lib/          jwt (чтение sub из токена), errors (разбор detail API)
  pages/        AuthPage, BroadcastsPage, MessagesPage, ChatsPage, DeliveriesPage
  routes.tsx    маршруты react-router-dom
  styles.css    базовые стили, таблицы, карточки ошибок
  App.tsx       шапка навигации + <Outlet />
  main.tsx      точка входа
```

## Поток авторизации

1. Подключается `max-web-app.js`; при наличии `window.WebApp.initData` внутри MAX выполняется автоматический `POST /auth/max/init`.
2. Если `password_required = true` (первый вход пользователя MAX), показывается форма **секретного ключа**; после успешного `POST /auth/max/password` в БД выставляется флаг, дальше ключ не запрашивается.
3. `access_token` сохраняется в `localStorage` и передаётся как `Authorization: Bearer ...`.

В обычном браузере можно вставить `initData` вручную и нажать «Продолжить».

## UI

- **Рассылки** — ручной запуск стартовой рассылки, ссылка на очередь доставок.
- **Сообщения** — CRUD текста рассылок (автор берётся из JWT).
- **Беседы** — CRUD локального каталога (`max_chat_id`, название, активность).
- **Доставки** — постановка в очередь (сейчас / по расписанию), список с пагинацией, отмена; в форме указываются внешние `max_chat_id`.
