<?php

declare(strict_types=1);

use App\Core\Logging\ServiceNameProcessor;
use Monolog\Formatter\JsonFormatter;
use Monolog\Handler\NullHandler;
use Monolog\Handler\StreamHandler;
use Monolog\Processor\PsrLogMessageProcessor;

return [
    'default' => 'stdout',
    'deprecations' => [
        'channel' => 'null',
        'trace' => false,
    ],
    'channels' => [
        // JSON в stdout: уровень, время, сообщение, контекст, extra — request_id (Context) и имя сервиса
        'stdout' => [
            'driver' => 'monolog',
            'level' => env('LOG_LEVEL', 'info'),
            'handler' => StreamHandler::class,
            'handler_with' => [
                'stream' => 'php://stdout',
            ],
            'formatter' => JsonFormatter::class,
            'processors' => [
                PsrLogMessageProcessor::class,
                ['processor' => ServiceNameProcessor::class, 'with' => ['service' => env('APP_NAME', 'parking-service')]],
            ],
        ],
        'null' => [
            'driver' => 'monolog',
            'handler' => NullHandler::class,
        ],
    ],
];
