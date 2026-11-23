<?php

declare(strict_types=1);

namespace App\Domains\Billing\VatRate\Exceptions;

use App\Core\Exceptions\NotFoundException;

/**
 * Ставка НДС не существует — 404.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class VatRateNotFoundException extends NotFoundException
{
    public function __construct()
    {
        parent::__construct('ставка НДС не найдена');
    }
}
