<?php

declare(strict_types=1);

namespace App\Core\Http;

/**
 * Заголовки HTTP, которые сервис читает или ставит сам.
 *
 * @author Имя Фамилия <name@example.com>
 */
enum HeaderEnum: string
{
    case REQUEST_ID = 'X-Request-ID';
    case CONTENT_TYPE_OPTIONS = 'X-Content-Type-Options';
    case CONTENT_TYPE = 'Content-Type';
    case ALLOW = 'Allow';
}
