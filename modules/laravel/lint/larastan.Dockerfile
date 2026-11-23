# The image of `larastan_scan.py`: composer:2 plus the PHP extensions a Laravel application commonly needs at boot
# (phpredis, pcntl, sockets, bcmath, PostgreSQL and MySQL drivers) — without them the boot fails («Class "Redis" not
# found») and Larastan analyses nothing. Built once by the script, tagged by this file's hash.
FROM composer:2
RUN apk add --no-cache postgresql-dev linux-headers $PHPIZE_DEPS \
 && pecl install redis \
 && docker-php-ext-enable redis \
 && docker-php-ext-install pcntl sockets bcmath pdo_pgsql pdo_mysql \
 && apk del $PHPIZE_DEPS linux-headers
