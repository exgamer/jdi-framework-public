<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\Exceptions;

use App\Core\Exceptions\UnprocessableException;

/**
 * Условный UPDATE перехода не изменил строку: состояние сменил параллельный запрос (или занят уникальный индекс тарифа по умолчанию) — 422.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TariffStateChangedException extends UnprocessableException
{
    public function __construct()
    {
        parent::__construct('состояние тарифа изменилось, повторите запрос');
    }
}
