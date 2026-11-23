<?php

declare(strict_types=1);

return [
    'name' => env('APP_NAME', 'parking-service'),
    'env' => env('APP_ENV', 'production'),
    // Только для локальной разработки
    'debug' => (bool) env('APP_DEBUG', false),
    'url' => env('APP_URL', 'http://localhost'),
    'timezone' => 'UTC',
    // Тексты ошибок проверки входа — lang/ru
    'locale' => 'ru',
    'fallback_locale' => 'en',
    // Версия и коммит сборки: передаются в образ (Dockerfile, ARG) и отдаются в /health/*
    'version' => env('APP_VERSION', ''),
    'commit' => env('APP_COMMIT', ''),
];
