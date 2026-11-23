<?php

declare(strict_types=1);

namespace App\Domains\Identity\Admin\Exceptions;

use RuntimeException;

/**
 * Токен валиден, но не принимается: чужой guard, администратор не найден или отозван.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class UnauthorizedException extends RuntimeException
{
}
