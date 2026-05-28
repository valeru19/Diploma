FROM nginx:1.27-alpine AS runtime

RUN mkdir -p /etc/nginx/templates /etc/nginx/includes /etc/nginx/ssl
COPY nginx.ssl.conf /etc/nginx/templates/nginx.ssl.conf
COPY nginx.http-only.conf /etc/nginx/templates/nginx.http-only.conf
COPY nginx.gateway-locations.inc /etc/nginx/includes/nginx.gateway-locations.inc
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

EXPOSE 80 443

ENTRYPOINT ["/docker-entrypoint.sh"]
