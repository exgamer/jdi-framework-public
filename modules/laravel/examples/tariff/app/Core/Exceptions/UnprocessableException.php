<?php

declare(strict_types=1);

namespace App\Core\Exceptions;

/**
 * Нарушение бизнес-правила или конфликт с текущим состоянием записи — 422 без полей.
 *
 * @author Имя Фамилия <name@example.com>
 */
class UnprocessableException extends AppException
{
}
