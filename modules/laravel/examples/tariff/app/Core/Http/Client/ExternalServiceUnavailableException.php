<?php

declare(strict_types=1);

namespace App\Core\Http\Client;

/**
 * Внешний сервис недоступен: соединение не установлено — 503.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class ExternalServiceUnavailableException extends ExternalServiceException
{
}
