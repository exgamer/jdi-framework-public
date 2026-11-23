<?php

declare(strict_types=1);

namespace App\Core\Http\Client;

/**
 * Внешний сервис не ответил за таймаут попытки — 504.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class ExternalServiceTimeoutException extends ExternalServiceException
{
}
