<?php

declare(strict_types=1);

return [
    // Реестр лимитов цен cityparking: оба обязательны; таймаут одной попытки — секунды
    'cityparking' => [
        'base_url' => env('CITYPARKING_BASE_URL'),
        'timeout_seconds' => env('CITYPARKING_TIMEOUT_SECONDS'),
    ],
];
