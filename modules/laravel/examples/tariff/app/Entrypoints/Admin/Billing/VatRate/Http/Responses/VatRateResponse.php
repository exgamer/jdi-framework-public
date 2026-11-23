<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Billing\VatRate\Http\Responses;

use App\Domains\Billing\VatRate\Entities\VatRate;
use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\JsonResource;
use OpenApi\Attributes as OA;

/**
 * Ставка НДС в ответе админки; обёртку `data` ставит api.response.
 *
 * @property VatRate $resource
 *
 * @author Имя Фамилия <name@example.com>
 */
#[OA\Schema(
    schema: 'VatRate',
    required: ['id', 'name', 'percent'],
    properties: [
        new OA\Property(property: 'id', type: 'integer', example: 1),
        new OA\Property(property: 'name', type: 'string', example: 'Стандартная'),
        new OA\Property(property: 'percent', description: 'Ставка в целых процентах', type: 'integer', example: 12),
    ],
    type: 'object',
)]
final class VatRateResponse extends JsonResource
{
    /**
     * @return array<string, mixed>
     */
    public function toArray(Request $request): array
    {
        return [
            'id' => $this->resource->id,
            'name' => $this->resource->name,
            'percent' => $this->resource->percent,
        ];
    }
}
