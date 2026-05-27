# MAX Broadcast Mini App (frontend)

Vite + React + TypeScript клиент для backend [`max-backend`](../max-backend/README.md) (репозиторий: https://git.next-core.ru/project/bot-max-pstu/max-frontend).

Запускается внутри MAX Mini App (`window.WebApp.initData`) или в браузере для отладки.

**Карта исходников для разработчиков:** [`src/README.md`](src/README.md) — слои, авторизация через cookie, поток медиа и валидация.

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

После сборки статика в `dist/`. Публичный путь mini app: **`/miniapp/`** (см. `base` в `vite.config.ts`).

В кабинете MAX укажите, например:

```text
https://maxbotpnipu.ru/miniapp/
```

### Docker + TLS в контейнере

```powershell
# из max-backend
docker compose build frontend
docker compose up -d frontend
```

Сертификаты: `ssl/fullchain.pem` и `ssl/privkey.pem` — см. [`ssl/README.md`](ssl/README.md). Порты: **8080→80**, **8443→443**.

## Структура

```
src/
  api/           axios: auth, messages, chats, deliveries, media
  auth/          AuthContext (HttpOnly cookie), RequireAuth, maxWebApp
  components/    MediaAttachmentPicker, AppBrand, ThemeToggle, EmptyState, Skeleton
  lib/           validation, mediaLimits, uploadMessageMedia, sessionErrors, errors
  theme/         ThemeContext, сохранение темы в localStorage
  pages/         AuthPage, MessagesPage, ChatsPage, DeliveriesPage, DeliveryHistoryPage
  routes.tsx     маршруты react-router-dom
  styles.css     тёмная/светлая тема, карточки, таблицы очереди, сетка бесед
  App.tsx        шапка (скрытие при скролле вниз), навигация, <Outlet />
  main.tsx       точка входа, провайдеры темы и авторизации
```

Ручной запуск стартовой рассылки (`POST /broadcast/startup`) в UI **не выводится**; эндпоинт остаётся на бэкенде для вызовов вне мини-приложения.

## Поток авторизации

1. Подключается `max-web-app.js`; при наличии `window.WebApp.initData` внутри MAX выполняется автоматический `POST /auth/max/init`.
2. Если `password_required = true` (первый вход пользователя MAX), показывается форма **секретного ключа**; после успешного `POST /auth/max/password` в БД выставляется `password_verified`, дальше ключ не запрашивается.
3. Бэкенд выставляет JWT в **HttpOnly** cookie (`max_access_token`); JavaScript не читает токен. Сессия проверяется через `GET /auth/max/me`, выход — `POST /auth/max/logout`.

На бэкенде для `/auth/max/password` действуют лимиты: по IP (SlowAPI) и по пользователю MAX (Redis backoff/lockout). При блокировке API отвечает **429** с `Retry-After`.

При **401** (и при отдельных **403**, не связанных с ACL ресурса) axios-интерцептор сбрасывает сессию и перенаправляет на `/auth`.

Валидация доставки (`scheduled_at` в будущем, положительные уникальные `chat_ids`, лимит 100) — в `src/lib/validation.ts` и на бэкенде в Pydantic/DTO.

В обычном браузере можно вставить `initData` вручную и нажать «Продолжить».

## UI

- **Сообщения** — текст и до 10 вложений; загрузка через `POST /media/upload`; в MAX: несколько фото — одним сообщением, документы и смешанные типы — отдельными (см. подсказку в форме).
- **Беседы** — каталог из MAX: карточки с названием, активность, синхронизация с платформой.
- **Очередь доставки** (`/deliveries`) — отправка сейчас / по расписанию, таблица очереди.
- **История отправки** (`/deliveries/history`) — журнал `broadcast_logs` (успех/ошибка, источник, текст сообщения); см. [`документация/ИСТОРИЯ_ОТПРАВКИ.md`](../документация/ИСТОРИЯ_ОТПРАВКИ.md).
- Футер: **«При поддержке NextCore»** / ООО «Нексткор».
- **Тема** — переключатель светлая / тёмная (сохраняется в `localStorage`).
- **Адаптив** — «Сообщения»: карточки на всю ширину; кнопки «Изменить»/«Удалить» справа столбиком, при ≤480px — внизу в ряд на всю ширину (без подписи «Действия»). «История отправки»: карточки при ≤720px. Шапка: при узком контейнере навигация 2×2, выход и тема справа. См. `src/README.md`, `styles.css`.
- Шрифт **Inter** (Google Fonts), подключение в `index.html`.

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../документация/ПРАВИЛА_КОДА.md). Карта `src/`: [`src/README.md`](src/README.md).

- JWT только HttpOnly cookie; `withCredentials`; `localStorage` — только тема.
- API-вызовы в `src/api/*`; страницы не дублируют URL и не хранят токен.
- Медиа: `MediaKindIcon` (SVG), лимиты в `lib/mediaLimits.ts`.
- CSS: переменные темы; без `color-mix` в проблемных блоках; совместимость scrollbar.
