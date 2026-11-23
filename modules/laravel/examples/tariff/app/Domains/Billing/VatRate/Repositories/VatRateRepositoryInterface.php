<?php

declare(strict_types=1);

namespace App\Domains\Billing\VatRate\Repositories;

use App\Domains\Billing\VatRate\Entities\VatRate;

/**
 * Ставки НДС в хранилище; справочник без владельца — без скоупа, не найдена — null.
 *
 * @author Имя Фамилия <name@example.com>
 */
interface VatRateRepositoryInterface
{
    public function getById(int $id): ?VatRate;

    /**
     * Сохранённая ставка с id.
     */
    public function create(VatRate $vatRate): VatRate;
}
