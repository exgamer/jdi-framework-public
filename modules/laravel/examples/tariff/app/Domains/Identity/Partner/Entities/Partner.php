<?php

declare(strict_types=1);

namespace App\Domains\Identity\Partner\Entities;

use App\Common\Enums\CurrencyEnum;

/**
 * Партнёр — владелец тарифов; только для чтения.
 *
 * @author Имя Фамилия <name@example.com>
 */
final readonly class Partner
{
    /**
     * @param bool $isActive партнёр работает; отключённому новые тарифы не заводятся
     * @param CurrencyEnum $currency валюта расчётов; тарифы заводятся только в ней
     */
    public function __construct(
        public int $id,
        public bool $isActive,
        public CurrencyEnum $currency,
    ) {
    }
}
