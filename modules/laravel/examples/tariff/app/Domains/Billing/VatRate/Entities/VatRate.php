<?php

declare(strict_types=1);

namespace App\Domains\Billing\VatRate\Entities;

use App\Domains\Billing\VatRate\DTO\NewVatRateDto;

/**
 * Ставка НДС — справочник без владельца и без переходов состояния.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class VatRate
{
    /**
     * Сборка с сохранённым состоянием — для мапперов хранилища и тестов; новая ставка — create().
     *
     * @param ?int $id null — ещё не сохранена
     * @param int $percent ставка в целых процентах: 12 — 12 %, 0 — нулевая ставка
     */
    public function __construct(
        public readonly ?int $id,
        public readonly string $name,
        public readonly int $percent,
    ) {
    }

    public static function create(NewVatRateDto $dto): self
    {
        return new self(
            id: null,
            name: $dto->name,
            percent: $dto->percent,
        );
    }
}
