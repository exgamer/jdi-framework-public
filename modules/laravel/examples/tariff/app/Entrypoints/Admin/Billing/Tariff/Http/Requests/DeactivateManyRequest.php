<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Billing\Tariff\Http\Requests;

use App\Core\Http\Requests\ApiRequest;
use OpenApi\Attributes as OA;

/**
 * Формат тела отключения выбранных тарифов: непустой список id без повторов, не больше MAX_IDS; существование и скоуп —
 * в Command.
 *
 * @author Имя Фамилия <name@example.com>
 */
#[OA\Schema(
    schema: 'TariffDeactivateManyRequest',
    required: ['ids'],
    properties: [
        new OA\Property(property: 'ids', description: 'ID тарифов, без повторов', type: 'array', items: new OA\Items(type: 'integer', minimum: 1), maxItems: DeactivateManyRequest::MAX_IDS, minItems: 1),
    ],
    type: 'object',
)]
final class DeactivateManyRequest extends ApiRequest
{
    public const MAX_IDS = 100;

    /**
     * @return array<string, mixed>
     */
    public function rules(): array
    {
        return [
            'ids' => ['required', 'array', 'list', 'min:1', 'max:' . self::MAX_IDS],
            'ids.*' => ['required', 'distinct', ...self::idRules()],
        ];
    }

    /**
     * @return list<int>
     */
    public function ids(): array
    {
        /** @var list<int|string> $ids */
        $ids = $this->validated('ids');

        return array_map(intval(...), $ids);
    }
}
