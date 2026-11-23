<?php

declare(strict_types=1);

namespace App\Domains\Billing\VatRate\DTO;

/**
 * Поля новой ставки НДС.
 *
 * @author Имя Фамилия <name@example.com>
 */
final readonly class NewVatRateDto
{
    /**
     * @param int $percent целые проценты
     */
    public function __construct(
        public string $name,
        public int $percent,
    ) {
    }
}
