# Зависимости: без dev-пакетов и скриптов; ext-pdo_pgsql есть только в образе запуска
FROM composer:2.8 AS vendor
WORKDIR /app
COPY composer.json composer.lock* ./
RUN composer install --no-dev --no-scripts --no-autoloader --no-interaction --no-progress --ignore-platform-req=ext-pdo_pgsql
COPY . .
RUN composer dump-autoload --no-dev --optimize --classmap-authoritative

# Запуск: FrankenPHP без worker-режима, непривилегированный пользователь
FROM dunglas/frankenphp:1.9-php8.4-alpine
ARG VERSION=dev
ARG COMMIT=
ENV APP_VERSION=${VERSION} APP_COMMIT=${COMMIT} APP_ENV=production APP_DEBUG=false
RUN install-php-extensions pdo_pgsql opcache \
 && cp "$PHP_INI_DIR/php.ini-production" "$PHP_INI_DIR/php.ini"
COPY docker/php.ini "$PHP_INI_DIR/conf.d/zz-app.ini"
COPY docker/Caddyfile /etc/frankenphp/Caddyfile
WORKDIR /app
COPY --from=vendor /app /app
RUN chown -R www-data:www-data /app/storage /app/bootstrap/cache /data/caddy /config/caddy
USER www-data
EXPOSE 8080
# Конфиг кешируется при старте, а не при сборке: env окружения в образ не запекается
CMD ["sh", "-c", "php artisan config:cache && php artisan route:cache && exec frankenphp run --config /etc/frankenphp/Caddyfile"]
