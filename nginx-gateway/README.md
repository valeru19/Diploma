# nginx-gateway — шлюз и точка входа

`nginx-gateway` — это отдельный Docker-контейнер с веб-сервером **nginx**, который служит **единой точкой входа** во всю систему. Снаружи виден только он: внешние клиенты обращаются к gateway, а тот уже «прячет» за собой два внутренних сервиса — фронтенд (мини-приложение) и бэкенд (REST API) — и при необходимости добавляет HTTPS (шифрование канала).

> **Поясним базовые понятия.**
> - **nginx** — популярный веб-сервер, который здесь работает в роли **реверс-прокси**: принимает входящие HTTP/HTTPS-запросы и перенаправляет их во внутренние сервисы, возвращая клиенту их ответ.
> - **Реверс-прокси** — «посредник со стороны сервера»: клиент не знает, какой именно внутренний сервис его обслужил.
> - **TLS / HTTPS** — шифрование соединения. Для TLS нужны сертификат и приватный ключ (см. подкаталог [`ssl/`](ssl/README.md)).
> - **location** в nginx — правило: «запросы по такому-то пути отправляй туда-то».

## Роль в архитектуре

В составе `docker-compose.yml` (корень монорепо) gateway — единственный контейнер, чьи порты опубликованы наружу (`8080:80` и `8443:443`). Он маршрутизирует запросы так:

| Путь запроса | Куда направляется | Что это |
|--------------|-------------------|---------|
| `/api/*` | `host.docker.internal:8000` | Бэкенд `bot-app` (FastAPI, REST API) |
| `/` и `/miniapp/*` | `frontend:4173` | Мини-приложение (статика Vite SPA) |
| `GET /` | редирект на `/miniapp/` | Удобный вход в мини-приложение |

> **Почему API адресуется через `host.docker.internal:8000`, а не по имени контейнера.** На сервере исходящий HTTPS к `platform-api.max.ru` из Docker-сети (bridge) блокируется, поэтому `bot-app` запускают в **сети хоста** (`network_mode: host`) — он слушает порт хоста `8000`. Gateway же остаётся в bridge-сети и достаёт API через специальное имя `host.docker.internal` (для этого в compose задан `extra_hosts: "host.docker.internal:host-gateway"`). Фронтенд блокировка не затрагивает, поэтому он адресуется по обычному имени контейнера `frontend`.

Перед контейнерным gateway в продакшене обычно стоит **хостовый** nginx сервера (терминирует домен и проксирует всё на `127.0.0.1:8080`) — см. ниже `host-nginx.max-broadcast-proxy.conf.example`.

## Состав каталога

| Файл | Назначение |
|------|------------|
| `Dockerfile` | Сборка образа gateway на базе `nginx:1.27-alpine`. |
| `docker-entrypoint.sh` | Скрипт запуска: выбирает HTTP-only или HTTPS-режим в зависимости от наличия сертификатов. |
| `nginx.ssl.conf` | Шаблон конфигурации с HTTPS (слушает 80 и 443). |
| `nginx.http-only.conf` | Шаблон конфигурации без HTTPS (слушает только 80). |
| `nginx.gateway-locations.inc` | Единственный набор `location`-правил (маршрутизация `/api`, `/miniapp`, статика); вшит в образ при сборке. |
| `host-nginx.max-broadcast-proxy.conf.example` | Пример конфигурации **хостового** nginx (перед gateway). |
| `.gitignore` | Исключает приватные файлы сертификатов из Git. |
| `ssl/` | Каталог для TLS-сертификатов (`fullchain.pem`, `privkey.pem`) — см. [`ssl/README.md`](ssl/README.md). |
| `README.md` | Этот документ. |

## Сборка образа: `Dockerfile`

```dockerfile
FROM nginx:1.27-alpine AS runtime
RUN mkdir -p /etc/nginx/templates /etc/nginx/includes /etc/nginx/ssl
COPY nginx.ssl.conf       /etc/nginx/templates/nginx.ssl.conf
COPY nginx.http-only.conf /etc/nginx/templates/nginx.http-only.conf
COPY nginx.gateway-locations.inc /etc/nginx/includes/nginx.gateway-locations.inc
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh
EXPOSE 80 443
ENTRYPOINT ["/docker-entrypoint.sh"]
```

Что здесь происходит и зачем:

- Базовый образ **`nginx:1.27-alpine`** — компактная сборка nginx на Alpine Linux.
- Создаются три каталога: `templates` (заготовки конфигов), `includes` (подключаемые фрагменты `location`), `ssl` (точка монтирования сертификатов).
- Оба **шаблона** (`nginx.ssl.conf` и `nginx.http-only.conf`) кладутся в `templates/` — выбор между ними делается **в момент запуска**, а не при сборке.
- Набор `location`-правил (`nginx.gateway-locations.inc`) кладётся в `includes/` и подключается из активного конфига директивой `include`.
- `ENTRYPOINT` — скрипт `docker-entrypoint.sh`, который и собирает финальную конфигурацию.
- `EXPOSE 80 443` — образ слушает HTTP и HTTPS; наружу они пробрасываются как `8080`/`8443` (в `docker-compose.yml`).

> **Шаблон vs итоговый конфиг.** Шаблоны лежат в `/etc/nginx/templates/`. Скрипт запуска копирует нужный шаблон в `/etc/nginx/conf.d/default.conf` — это и есть рабочая конфигурация, которую nginx читает при старте.

## Логика запуска: `docker-entrypoint.sh`

```sh
CERT="/etc/nginx/ssl/fullchain.pem"
KEY="/etc/nginx/ssl/privkey.pem"
# если CERT или KEY отсутствуют → копируем nginx.http-only.conf (только :80)
# если оба на месте              → копируем nginx.ssl.conf (:80 и :443)
exec nginx -g "daemon off;"
```

Алгоритм:

1. Проверяет наличие файлов `fullchain.pem` (цепочка сертификатов) и `privkey.pem` (приватный ключ) в `/etc/nginx/ssl`.
2. **Если хотя бы одного нет** — копирует `nginx.http-only.conf` и стартует в режиме HTTP-only на порту 80 (в лог пишется соответствующее сообщение). Это позволяет поднять систему даже без сертификатов (например, когда HTTPS терминирует вышестоящий хостовый nginx).
3. **Если оба файла есть** — копирует `nginx.ssl.conf` и поднимает и HTTP (:80), и HTTPS (:443).
4. Запускает nginx в **foreground** (`daemon off;`) — обязательное условие для процесса внутри контейнера, чтобы контейнер не завершился сразу.

Сертификаты монтируются в контейнер из каталога `ssl/` (в `docker-compose.yml`: `./nginx-gateway/ssl:/etc/nginx/ssl:ro`, режим `ro` — только чтение).

## Конфигурации nginx

### `nginx.ssl.conf` — режим с HTTPS

Содержит два `server`-блока:

- **`server { listen 80; … }`** — принимает HTTP. Если запрос пришёл уже как HTTPS (через вышестоящий прокси, заголовок `X-Forwarded-Proto: https`), обслуживает его напрямую; иначе делает редирект `301` на `https://`. Логика «перенаправлять ли на HTTPS» реализована через переменную `$redirect_http_to_https` и `map $http_x_forwarded_proto`.
- **`server { listen 443 ssl; http2 on; … }`** — принимает HTTPS: подключает сертификат (`fullchain.pem`) и ключ (`privkey.pem`), настраивает кэш TLS-сессий и протоколы `TLSv1.2`/`TLSv1.3`.

Оба блока подключают общий набор маршрутов: `include /etc/nginx/includes/nginx.gateway-locations.inc;`.

> **`map $http_x_forwarded_proto $forwarded_proto`** — вычисляет «настоящий» протокол: если вышестоящий прокси сообщил его в заголовке `X-Forwarded-Proto`, берётся он, иначе — схема текущего запроса (`$scheme`). Так бэкенд узнаёт, что исходно соединение было по HTTPS.

### `nginx.http-only.conf` — режим без HTTPS

Один `server`-блок на порту 80, подключающий тот же `nginx.gateway-locations.inc`. Используется, когда сертификатов нет (их отсутствие выбирает `docker-entrypoint.sh`) — типично, когда TLS терминирует хостовый nginx, а контейнерный gateway работает по HTTP «за ним».

### `nginx.gateway-locations.inc` — правила маршрутизации

Подключаемый фрагмент (не самостоятельный конфиг) с общими `location`-ами. Ключевые элементы:

- `client_max_body_size 64m;` — разрешает загрузку файлов до 64 МБ (для медиа-вложений).
- `error_page 502 503 504 /50x.html;` — единая обработка ошибок шлюза.
- `location = /` → редирект `301` на `/miniapp/`; `location = /miniapp` → редирект на `/miniapp/` (нормализация пути).
- `location /api/` → `proxy_pass http://host.docker.internal:8000/;` — проксирование к бэкенду с таймаутами (`connect 10s`, `send`/`read 120s`), пробросом заголовков (`Host`, `X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto`, `Origin`, `Cookie`) и сквозной передачей `Set-Cookie` (важно для HttpOnly cookie сессии). Увеличены буферы прокси.
- `location /` → `proxy_pass http://frontend:4173/;` — всё остальное на фронтенд, с пробросом стандартных заголовков.

> **Зачем проброс `Cookie` и `Set-Cookie`.** Сессия мини-приложения хранится в HttpOnly cookie. Чтобы вход работал, gateway должен передавать cookie от клиента к бэкенду и возвращать `Set-Cookie` от бэкенда клиенту без изменений.

> **Обход блокировки MAX API.** На продакшен-сервере исходящий HTTPS к `platform-api.max.ru` из Docker bridge недоступен. Поэтому `bot-app`/`bot-worker` в `network_mode: host`, а этот include уже направляет `/api/` на `host.docker.internal:8000` — отдельный дублирующий конфиг не нужен. Подробнее — корневой [`README.md`](../README.md) и `docker-compose.yml`.

## Хостовый nginx: `host-nginx.max-broadcast-proxy.conf.example`

Это **пример** (расширение `.example` — файл-образец, не активная конфигурация) для nginx **самого сервера**, который стоит **перед** контейнерным gateway. Назначение — терминировать публичный домен и направлять весь трафик на контейнерный gateway (а не напрямую на `bot-app:8000`).

Что в примере:

- Редирект всего HTTP (`:80`) на HTTPS для доменов `maxbotpnipu.ru` и `www.maxbotpnipu.ru`.
- Блок HTTPS (`:443 ssl http2`) с сертификатами Let's Encrypt (`/etc/letsencrypt/live/maxbotpnipu.ru/...`).
- Заголовки, разрешающие открывать mini app во встроенном окне MAX: снятие `X-Frame-Options` и `Content-Security-Policy` с `frame-ancestors` для `web.max.ru`, `max.ru`, `maxbotpnipu.ru`.
- `location /` → `proxy_pass http://127.0.0.1:8080;` (на контейнерный gateway), с поддержкой WebSocket-апгрейда, пробросом `X-Forwarded-*` и сквозной передачей `Set-Cookie`.

Подключение примера на сервере (как указано в комментарии файла):

```bash
sudo ln -sf /etc/nginx/sites-available/max-broadcast-proxy.conf /etc/nginx/sites-enabled/max-broadcast-proxy.conf
sudo rm -f /etc/nginx/sites-enabled/max-broadcast
sudo nginx -t && sudo systemctl reload nginx
```

> **`frame-ancestors` и `X-Frame-Options`.** Эти заголовки определяют, каким сайтам разрешено встраивать страницу в `<iframe>`/WebView. MAX открывает mini app внутри своего клиента, поэтому домены MAX должны быть явно разрешены, иначе мини-приложение не отобразится.

## TLS-сертификаты

Каталог [`ssl/`](ssl/README.md) — место для сертификата `fullchain.pem` и ключа `privkey.pem`, которые монтируются в контейнер только для чтения. Наличие этих файлов автоматически переключает gateway в режим HTTPS. Приватные файлы (`*.pem`, `*.crt`, `*.key`) исключены из Git через `.gitignore`. Подробности — в [`ssl/README.md`](ssl/README.md).

## Порты и сетевые особенности (сводка)

- Наружные порты контейнера: `8080` (HTTP) и `8443` (HTTPS) — заданы в корневом `docker-compose.yml`.
- `bot-app` слушает `8000` в сети хоста; gateway обращается к нему через `host.docker.internal:8000`.
- `frontend` слушает `4173` в bridge-сети; адресуется по имени `frontend`.
- Проверки доступности (используются в скриптах `scripts/deploy-prod.sh` и `scripts/restart-prod.sh`): `http://127.0.0.1:8080/api/health/ready`, `http://127.0.0.1:8080/miniapp/`, а для HTTPS — `https://127.0.0.1:8443/...`.
