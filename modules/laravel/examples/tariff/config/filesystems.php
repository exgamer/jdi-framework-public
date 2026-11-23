<?php

declare(strict_types=1);

return [
    'default' => 'local',
    'disks' => [
        // Файлов сервис не отдаёт: без serve Laravel не регистрирует маршруты storage/{path}
        'local' => [
            'driver' => 'local',
            'root' => storage_path('app/private'),
            'serve' => false,
            'throw' => false,
            'report' => false,
        ],
    ],
];
