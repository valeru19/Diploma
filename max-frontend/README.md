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
  api/           HTTP-клиент (axios): auth, messages, chats, deliveries
  auth/          AuthContext (JWT в localStorage), RequireAuth, maxWebApp (initData)
  components/    AppBrand, ThemeToggle, EmptyState, Skeleton
  lib/           jwt, errors, text (превью строк)
  theme/         ThemeContext, сохранение темы в localStorage
  pages/         AuthPage, MessagesPage, ChatsPage, DeliveriesPage
  routes.tsx     маршруты react-router-dom
  styles.css     тёмная/светлая тема, карточки, таблицы очереди, сетка бесед
  App.tsx        шапка (скрытие при скролле вниз), навигация, <Outlet />
  main.tsx       точка входа, провайдеры темы и авторизации
```

Ручной запуск стартовой рассылки (`POST /broadcast/startup`) в UI **не выводится**; эндпоинт остаётся на бэкенде для вызовов вне мини-приложения.

## Поток авторизации

1. Подключается `max-web-app.js`; при наличии `window.WebApp.initData` внутри MAX выполняется автоматический `POST /auth/max/init`.
2. Если `password_required = true` (первый вход пользователя MAX), показывается форма **секретного ключа**; после успешного `POST /auth/max/password` в БД выставляется флаг, дальше ключ не запрашивается.
3. `access_token` сохраняется в `localStorage` и передаётся как `Authorization: Bearer ...`.

В обычном браузере можно вставить `initData` вручную и нажать «Продолжить».

## UI

- **Сообщения** — создание и редактирование текста рассылок (автор из JWT); список с таблицей.
- **Беседы** — каталог из MAX: карточки с названием, активность, синхронизация с платформой.
- **Очередь доставки сообщений** (`/deliveries`) — выбор сообщения и бесед MAX, «Отправить сейчас» / планировщик даты-времени, таблица очереди с пагинацией и отменой.
- **Тема** — переключатель светлая / тёмная (сохраняется в `localStorage`).
- Шрифт **Inter** (Google Fonts), подключение в `index.html`.
