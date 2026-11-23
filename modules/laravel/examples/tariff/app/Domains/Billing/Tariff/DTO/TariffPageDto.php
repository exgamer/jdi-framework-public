<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\DTO;

use App\Domains\Billing\Tariff\Entities\Tariff;

/**
 * Страница списка тарифов.
 *
 * @author Имя Фамилия <name@example.com>
 */
final readonly class TariffPageDto
{
    /**
     * @param list<Tariff> $items
     * @param int $total всего тарифов по фильтру, не только на странице
     */
    public function __construct(
        public array $items,
        public int $total,
    ) {
    }
}
