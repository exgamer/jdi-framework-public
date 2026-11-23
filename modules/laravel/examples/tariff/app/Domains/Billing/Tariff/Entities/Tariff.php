<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\Entities;

use App\Common\Enums\CurrencyEnum;
use App\Domains\Billing\Tariff\DTO\NewTariffDto;
use App\Domains\Billing\Tariff\Exceptions\TariffInactiveException;

/**
 * Тариф партнёра. Состояние (по умолчанию, активен) меняют только переходы makeDefault() и deactivate().
 *
 * @author Имя Фамилия <name@example.com>
 */
final class Tariff
{
    /**
     * Сборка с сохранённым состоянием — для мапперов хранилища и тестов; новый тариф — create().
     *
     * @param ?int $id null — ещё не сохранён
     * @param CurrencyEnum $currency валюта расчётов партнёра
     * @param int $graceMinutes доп. время на выезд после оплаты, минуты; 0 — отключено
     * @param int $price цена часа стоянки в минимальных единицах валюты (тиын для KZT)
     * @param bool $isDefault тариф по умолчанию у партнёра, у партнёра он один
     * @param bool $isActive применяется к новым стоянкам; отключённый в работу не возвращается
     */
    public function __construct(
        public readonly ?int $id,
        public readonly int $partnerId,
        public readonly string $name,
        public readonly CurrencyEnum $currency,
        public readonly int $graceMinutes,
        public readonly int $price,
        private bool $isDefault,
        private bool $isActive,
    ) {
    }

    /**
     * Новый тариф: активный, не по умолчанию — флаг ставится отдельным переходом.
     */
    public static function create(NewTariffDto $dto): self
    {
        return new self(
            id: null,
            partnerId: $dto->partnerId,
            name: $dto->name,
            currency: $dto->currency,
            graceMinutes: $dto->graceMinutes,
            price: $dto->price,
            isDefault: false,
            isActive: true,
        );
    }

    public function isDefault(): bool
    {
        return $this->isDefault;
    }

    public function isActive(): bool
    {
        return $this->isActive;
    }

    /**
     * Переход «тариф по умолчанию» — только для активного.
     *
     * @throws TariffInactiveException
     */
    public function makeDefault(): void
    {
        if (! $this->isActive) {
            throw new TariffInactiveException();
        }

        $this->isDefault = true;
    }

    /**
     * Переход «отключён» — только для активного; отключённый перестаёт быть тарифом по умолчанию.
     *
     * @throws TariffInactiveException
     */
    public function deactivate(): void
    {
        if (! $this->isActive) {
            throw new TariffInactiveException();
        }

        $this->isActive = false;
        $this->isDefault = false;
    }
}
