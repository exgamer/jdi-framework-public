<?php

declare(strict_types=1);

namespace App\Core\Exceptions;

use RuntimeException;

/**
 * Ошибка сценария для клиента: текст уходит в ответ, в трекер ошибок не попадает.
 *
 * @author Имя Фамилия <name@example.com>
 */
abstract class AppException extends RuntimeException
{
}
