# Балансировщик gateway:
# - /api/*   -> bot-app (network_mode: host, слушает host:8000) через host.docker.internal
# - остальное -> frontend (SPA, bridge-сеть)
#
# bot-app/bot-worker в host-сети, т.к. из Docker bridge на этом сервере блокируется
# исходящий HTTPS к platform-api.max.ru. gateway (bridge) достаёт API по
# host.docker.internal (см. extra_hosts: host-gateway в docker-compose.yml).

client_max_body_size 64m;

error_page 502 503 504 /50x.html;
location = /50x.html {
    return 502;
}

location = / {
    return 301 /miniapp/;
}

location = /miniapp {
    return 301 /miniapp/;
}

location /api/ {
    proxy_pass http://host.docker.internal:8000/;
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

location / {
    proxy_pass http://frontend:4173/;
    proxy_http_version 1.1;

    proxy_set_header Host              $host;
    proxy_set_header X-Real-IP         $remote_addr;
    proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $forwarded_proto;
}
