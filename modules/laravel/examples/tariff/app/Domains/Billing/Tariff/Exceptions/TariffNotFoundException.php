<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\Exceptions;

use App\Core\Exceptions\NotFoundException;

/**
 * Тариф не существует или вне скоупа партнёров администратора — 404, как несуществующий.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TariffNotFoundException extends NotFoundException
{
    public function __construct()
    {
        parent::__construct('тариф не найден');
    }
}
