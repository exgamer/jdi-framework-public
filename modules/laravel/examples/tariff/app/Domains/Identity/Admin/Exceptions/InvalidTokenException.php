<?php

declare(strict_types=1);

namespace App\Domains\Identity\Admin\Exceptions;

use RuntimeException;

/**
 * Подпись, алгоритм или стандартные claims токена не прошли проверку; причина — в сообщении, клиенту не отдаётся.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class InvalidTokenException extends RuntimeException
{
}
