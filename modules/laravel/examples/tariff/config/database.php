<?php

declare(strict_types=1);

return [
    'default' => 'pgsql',
    'connections' => [
        'pgsql' => [
            'driver' => 'pgsql',
            // Обязательна: postgres://user:password@host:5432/db?sslmode=disable
            'url' => env('DATABASE_URL'),
            'charset' => 'utf8',
            'prefix' => '',
            'prefix_indexes' => true,
            'search_path' => 'public',
            'sslmode' => env('DATABASE_SSLMODE', 'prefer'),
            'options' => [
                PDO::ATTR_TIMEOUT => (int) env('DATABASE_CONNECT_TIMEOUT_SECONDS', 5),
            ],
            // Таймаут каждого запроса к БД — на стороне Postgres; ключ читается с laravel/framework 13.33.0 (composer.json)
            'server_options' => [
                'statement_timeout' => (int) env('DATABASE_STATEMENT_TIMEOUT_MS', 5000),
            ],
        ],
    ],
    'migrations' => [
        'table' => 'migrations',
        'update_date_on_publish' => true,
    ],
];
