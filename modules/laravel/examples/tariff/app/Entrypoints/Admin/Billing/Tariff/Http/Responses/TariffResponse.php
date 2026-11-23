<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Billing\Tariff\Http\Responses;

use App\Common\Enums\CurrencyEnum;
use App\Domains\Billing\Tariff\Entities\Tariff;
use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\JsonResource;
use OpenApi\Attributes as OA;

/**
 * Тариф в ответе админки; обёртку `data` ставит api.response.
 *
 * @property Tariff $resource
 *
 * @author Имя Фамилия <name@example.com>
 */
#[OA\Schema(
    schema: 'Tariff',
    required: ['id', 'partner_id', 'name', 'currency', 'grace_minutes', 'price', 'is_default', 'is_active'],
    properties: [
        new OA\Property(property: 'id', type: 'integer', example: 1),
        new OA\Property(property: 'partner_id', type: 'integer', example: 3),
        new OA\Property(property: 'name', type: 'string', example: 'Стандарт'),
        new OA\Property(property: 'currency', type: 'string', enum: CurrencyEnum::class, example: 'KZT'),
        new OA\Property(property: 'grace_minutes', description: 'Доп. время на выезд после оплаты, минуты; 0 — отключено', type: 'integer', example: 15),
        new OA\Property(property: 'price', description: 'Цена часа в минимальных единицах валюты', type: 'integer', example: 50000),
        new OA\Property(property: 'is_default', description: 'Тариф по умолчанию у партнёра', type: 'boolean', example: false),
        new OA\Property(property: 'is_active', description: 'Применяется к новым стоянкам', type: 'boolean', example: true),
    ],
    type: 'object',
)]
final class TariffResponse extends JsonResource
{
    /**
     * @return array<string, mixed>
     */
    public function toArray(Request $request): array
    {
        return [
            'id' => $this->resource->id,
            'partner_id' => $this->resource->partnerId,
            'name' => $this->resource->name,
            'currency' => $this->resource->currency->value,
            'grace_minutes' => $this->resource->graceMinutes,
            'price' => $this->resource->price,
            'is_default' => $this->resource->isDefault(),
            'is_active' => $this->resource->isActive(),
        ];
    }
}
