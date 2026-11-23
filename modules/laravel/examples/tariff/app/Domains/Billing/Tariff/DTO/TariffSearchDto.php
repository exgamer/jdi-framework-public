<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\DTO;

/**
 * Фильтр списка тарифов.
 *
 * @author Имя Фамилия <name@example.com>
 */
final readonly class TariffSearchDto
{
    /**
     * @param ?int $partnerId null — все партнёры скоупа
     * @param ?list<int> $partnerIds скоуп партнёров актора: null — без ограничения, пустой — ни одного
     * @param int $page с 1
     */
    public function __construct(
        public ?int $partnerId,
        public ?array $partnerIds,
        public int $page,
        public int $perPage,
    ) {
    }
}
