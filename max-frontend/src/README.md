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

## Адаптив (mini app)

- **`MessagesPage`** — всегда карточки (`messages-list-card`, `data-label` на полях). Кнопки в `td.data-table__actions`: по умолчанию блок справа, столбик (`flex-direction: column`); при **≤480px** — внизу карточки, в ряд на всю ширину (CSS grid `1fr 1fr`). Подпись «Действия» не выводится; у группы кнопок `aria-label`.
- **`DeliveryHistoryPage`** — при ≤720px карточки с `data-label`; на широком экране — таблица.
- **Шапка** (`App.tsx`, `styles.css`) — `@container (max-width: 899px)`: логотип сверху, 4 пункта меню 2×2, «Выйти» и `ThemeToggle` справа столбиком.
- **Прочие кнопки** — `.row` с двумя и более кнопками в один ряд; `--btn-group-max-w` ограничивает растягивание.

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
