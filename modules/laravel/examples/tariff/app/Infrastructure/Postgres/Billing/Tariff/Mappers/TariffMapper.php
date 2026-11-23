<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Billing\Tariff\Mappers;

use App\Domains\Billing\Tariff\Entities\Tariff;
use App\Infrastructure\Postgres\Billing\Tariff\Models\TariffModel;

/**
 * Строка billing.tariffs → сущность тарифа с сохранённым состоянием.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TariffMapper
{
    public static function toEntity(TariffModel $model): Tariff
    {
        return new Tariff(
            id: $model->id,
            partnerId: $model->partner_id,
            name: $model->name,
            currency: $model->currency,
            graceMinutes: $model->grace_minutes,
            price: $model->price,
            isDefault: $model->is_default,
            isActive: $model->is_active,
        );
    }
}
