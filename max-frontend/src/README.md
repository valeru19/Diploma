# Исходники фронтенда (MAX Broadcast Mini App)

Краткая карта для разработчика, который впервые открывает проект.

## Слои

```
main.tsx          → точка входа, тема, RouterProvider
routes.tsx        → маршруты + AuthProvider + RequireAuth
App.tsx           → шапка, навигация, Outlet страниц
pages/*           → экраны (UI + локальный state + вызов api/*)
api/*             → тонкие обёртки над REST (axios)
auth/*            → сессия (cookie), MAX WebApp SDK
lib/*             → валидация, ошибки API, медиа, подписи
components/*      → переиспользуемые блоки UI
theme/*           → светлая/тёмная тема (единственное использование localStorage)
```

## Авторизация (важно)

1. JWT **не** хранится в `localStorage` — только **HttpOnly cookie** (`withCredentials: true` в `api/client.ts`).
2. После `POST /auth/max/init` или `/password` сервер выставляет cookie; фронт вызывает `GET /auth/max/me` и кладёт результат в `AuthContext`.
3. При **401** (и части **403** про токен) interceptor вызывает `logout` + редирект на `/auth` (`sessionErrors.ts`).
4. После **«Выйти»** бэкенд сбрасывает `password_verified` — повторный вход только через initData + секретный ключ (без авто-входа, см. `logoutFlag.ts`).
5. `AuthPage` читает `window.WebApp.initData` из MAX SDK (`maxWebApp.ts`).

## История отправки

- `DeliveryHistoryPage` — `GET /deliveries?scope=history` (данные из `broadcast_logs` на бэкенде).
- `lib/broadcastSource.ts` — подписи поля `source`; таблица компактная, сообщение в одну строку с `title` для полного текста.
- `formatHistoryMessageLabel` — только текст/вложения из API, без `#id`.

## Адаптив (mini app, ≤720px)

- `MessagesPage` — список сообщений как карточки (`table-wrap--messages`, `data-label` на ячейках).
- `DeliveryHistoryPage` — записи истории как карточки; на ширине >720px — таблица с горизонтальной прокруткой при необходимости.
- Стили: `styles.css` — блоки `.messages-list-card` и `.data-table--history` в `@media (max-width: 720px)`.

## Поток данных: сообщение с вложениями

1. Пользователь выбирает файлы в `MediaAttachmentPicker` → в state только `File` (ещё не на сервере).
2. По «Создать» / «Сохранить» → `resolveMediaAssetIds()` → для каждого нового файла `POST /media/upload` → массив `media_asset_ids`.
3. `POST /messages` или `PATCH /messages/{id}` с текстом и id вложений.
4. Рассылка: `DeliveriesPage` → `sendNow` / `scheduleDelivery` с `message_primary_key` и `chat_ids` (внешние `max_chat_id`).

## Согласование с бэкендом

Правила в `lib/validation.ts` и `lib/mediaLimits.ts` должны совпадать с Pydantic и `media_validation.py` на API.

## Переменные окружения

- `VITE_API_BASE_URL` — базовый URL API (в dev часто `/api` через proxy Vite).

## Правила написания кода

Свод: [`документация/ПРАВИЛА_КОДА.md`](../../документация/ПРАВИЛА_КОДА.md).

- `pages/*` — UI и локальный state; REST только через `api/*`.
- `auth/*` — сессия через cookie + `AuthContext`; не добавлять JWT в storage.
- `components/*` — переиспользуемые блоки; иконки медиа — `MediaKindIcon`, не emoji.
- При 401/403 сессии — `sessionErrors.ts` + `logout`; валидация зеркалит бэкенд.
