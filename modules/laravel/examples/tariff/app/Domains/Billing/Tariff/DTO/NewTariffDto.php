<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\DTO;

use App\Common\Enums\CurrencyEnum;

/**
 * Поля нового тарифа без состояния.
 *
 * @author Имя Фамилия <name@example.com>
 */
final readonly class NewTariffDto
{
    /**
     * @param int $graceMinutes минуты; 0 — отключено
     * @param int $price минимальные единицы валюты
     */
    public function __construct(
        public int $partnerId,
        public string $name,
        public CurrencyEnum $currency,
        public int $graceMinutes,
        public int $price,
    ) {
    }
}
