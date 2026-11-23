<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Billing\VatRate\Repositories;

use App\Domains\Billing\VatRate\Entities\VatRate;
use App\Domains\Billing\VatRate\Repositories\VatRateRepositoryInterface;
use App\Infrastructure\Postgres\Billing\VatRate\Mappers\VatRateMapper;
use App\Infrastructure\Postgres\Billing\VatRate\Models\VatRateModel;

/**
 * Ставки НДС в billing.vat_rates: один запрос на метод.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class VatRateRepository implements VatRateRepositoryInterface
{
    public function getById(int $id): ?VatRate
    {
        $model = VatRateModel::query()->whereKey($id)->first();

        return $model === null ? null : VatRateMapper::toEntity($model);
    }

    public function create(VatRate $vatRate): VatRate
    {
        $model = new VatRateModel();
        $model->fill([
            'name' => $vatRate->name,
            'percent' => $vatRate->percent,
        ]);
        $model->save();

        return VatRateMapper::toEntity($model);
    }
}
