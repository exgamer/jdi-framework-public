<?php

declare(strict_types=1);

use App\Entrypoints\Admin\Http\Auth\AdminUser;
use App\Providers\AuthServiceProvider;

return [
    'defaults' => [
        'guard' => AdminUser::GUARD,
    ],
    'guards' => [
        AdminUser::GUARD => [
            'driver' => AuthServiceProvider::ADMIN_GUARD_DRIVER,
        ],
    ],
    // JWT RS256 сервиса авторизации: ключ и guard обязательны; допуск часов — секунды, 0 — без допуска
    'admin_jwt' => [
        'public_key_base64' => env('JWT_PUBLIC_KEY_BASE64'),
        'guard_name' => env('JWT_GUARD_NAME'),
        'leeway_seconds' => env('JWT_LEEWAY_SECONDS', 30),
    ],
];
