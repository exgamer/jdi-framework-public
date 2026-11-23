<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\Entities;

/**
 * Лимит цены партнёра из внешнего реестра; только для чтения.
 *
 * @author Имя Фамилия <name@example.com>
 */
final readonly class PriceLimit
{
    /**
     * @param int $maxPrice верхняя граница цены часа в минимальных единицах валюты тарифа
     */
    public function __construct(
        public int $partnerId,
        public int $maxPrice,
    ) {
    }
}
