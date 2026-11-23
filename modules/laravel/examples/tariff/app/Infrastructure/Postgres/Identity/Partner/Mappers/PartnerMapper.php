<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Identity\Partner\Mappers;

use App\Domains\Identity\Partner\Entities\Partner;
use App\Infrastructure\Postgres\Identity\Partner\Models\PartnerModel;

/**
 * Строка identity.partners → партнёр.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class PartnerMapper
{
    public static function toEntity(PartnerModel $model): Partner
    {
        return new Partner(
            id: $model->id,
            isActive: $model->is_active,
            currency: $model->currency,
        );
    }
}
