<?php

declare(strict_types=1);

namespace App\Core\Http\Client;

use RuntimeException;
use Throwable;

/**
 * Сбой вызова внешнего сервиса; код ответа клиенту выбирает обработчик ошибок по подклассу (502, 503, 504).
 *
 * @author Имя Фамилия <name@example.com>
 */
abstract class ExternalServiceException extends RuntimeException
{
    public function __construct(
        public readonly string $service,
        string $message,
        ?Throwable $previous = null,
    ) {
        parent::__construct($message, 0, $previous);
    }
}
