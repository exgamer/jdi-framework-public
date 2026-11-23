<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Billing\VatRate\Mappers;

use App\Domains\Billing\VatRate\Entities\VatRate;
use App\Infrastructure\Postgres\Billing\VatRate\Models\VatRateModel;

/**
 * Строка billing.vat_rates → сущность ставки НДС.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class VatRateMapper
{
    public static function toEntity(VatRateModel $model): VatRate
    {
        return new VatRate(
            id: $model->id,
            name: $model->name,
            percent: $model->percent,
        );
    }
}
