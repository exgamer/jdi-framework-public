# The PHP tools image of the framework's container runs (`php_tools.py`: Larastan of the laravel module, test coverage
# of `coverage.py`): composer:2 plus the PHP extensions an application commonly needs at boot (phpredis, pcntl,
# sockets, bcmath, PostgreSQL and MySQL drivers) — without them the boot fails («Class "Redis" not found») — and pcov
# for coverage (off by default; `coverage.py` turns it on with `-d pcov.enabled=1`). Built once by the script, tagged by this file's hash.
FROM composer:2
RUN apk add --no-cache postgresql-dev linux-headers $PHPIZE_DEPS \
 && pecl install redis pcov \
 && docker-php-ext-enable redis pcov \
 && docker-php-ext-install pcntl sockets bcmath pdo_pgsql pdo_mysql \
 && apk del $PHPIZE_DEPS linux-headers \
 && echo 'pcov.enabled=0' > "$PHP_INI_DIR/conf.d/zz-pcov-off.ini"
