#!/bin/sh
set -e

CERT="/etc/nginx/ssl/fullchain.pem"
KEY="/etc/nginx/ssl/privkey.pem"
TEMPLATE_DIR="/etc/nginx/templates"
CONF="/etc/nginx/conf.d/default.conf"

if [ ! -f "$CERT" ] || [ ! -f "$KEY" ]; then
  echo "nginx: TLS certs not found in /etc/nginx/ssl - starting HTTP-only on :80"
  cp "$TEMPLATE_DIR/nginx.http-only.conf" "$CONF"
else
  echo "nginx: TLS certs found - starting HTTP :80 and HTTPS :443"
  cp "$TEMPLATE_DIR/nginx.ssl.conf" "$CONF"
fi

exec nginx -g "daemon off;"

