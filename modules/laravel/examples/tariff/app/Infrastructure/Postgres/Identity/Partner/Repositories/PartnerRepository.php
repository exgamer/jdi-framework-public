<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Identity\Partner\Repositories;

use App\Domains\Identity\Partner\Entities\Partner;
use App\Domains\Identity\Partner\Repositories\PartnerRepositoryInterface;
use App\Infrastructure\Postgres\Identity\Partner\Mappers\PartnerMapper;
use App\Infrastructure\Postgres\Identity\Partner\Models\PartnerModel;

/**
 * Партнёры в identity.partners.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class PartnerRepository implements PartnerRepositoryInterface
{
    public function getById(int $id): ?Partner
    {
        $model = PartnerModel::query()->whereKey($id)->first();

        return $model === null ? null : PartnerMapper::toEntity($model);
    }
}
