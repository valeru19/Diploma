# Общие location для HTTP (80) и HTTPS (443). Подключается из шаблонов nginx.

client_max_body_size 64m;

root /usr/share/nginx/html;
index index.html;

error_page 502 503 504 /50x.html;
location = /50x.html {
    root /usr/share/nginx/html;
    internal;
}

# Корень и mini app без слэша → канонический URL для MAX.
location = / {
    return 301 /miniapp/;
}

location = /miniapp {
    return 301 /miniapp/;
}

# SPA: в dist файлы лежат в /assets, в HTML — /miniapp/assets/...
location /miniapp/ {
    rewrite ^/miniapp/(.*)$ /$1 break;
    try_files $uri $uri/ /index.html;
}

location /api/ {
    proxy_pass http://bot-app:8000/;
    proxy_http_version 1.1;

    proxy_connect_timeout 10s;
    proxy_send_timeout    120s;
    proxy_read_timeout    120s;

    proxy_set_header Host              $host;
    proxy_set_header X-Real-IP         $remote_addr;
    proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $forwarded_proto;
    proxy_set_header Origin            $http_origin;
    proxy_set_header Cookie            $http_cookie;
    proxy_pass_header Set-Cookie;

    proxy_buffer_size       16k;
    proxy_buffers           8 16k;
    proxy_busy_buffers_size 32k;
}
