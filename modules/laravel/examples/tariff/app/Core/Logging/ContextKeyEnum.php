<?php

declare(strict_types=1);

namespace App\Core\Logging;

/**
 * Ключи контекста запроса (`Illuminate\Support\Facades\Context`): попадают в каждую запись лога.
 *
 * @author Имя Фамилия <name@example.com>
 */
enum ContextKeyEnum: string
{
    case REQUEST_ID = 'request_id';
}
