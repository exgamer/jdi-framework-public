<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\Exceptions;

use App\Core\Exceptions\UnprocessableException;

/**
 * Переход недопустим для отключённого тарифа — 422.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TariffInactiveException extends UnprocessableException
{
    public function __construct()
    {
        parent::__construct('тариф отключён');
    }
}
