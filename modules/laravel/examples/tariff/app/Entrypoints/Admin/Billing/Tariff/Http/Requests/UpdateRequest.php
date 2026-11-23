<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Billing\Tariff\Http\Requests;

use App\Core\Http\Requests\RouteIdRequest;
use App\Domains\Billing\Tariff\Validators\TariffValidator;
use OpenApi\Attributes as OA;

/**
 * Формат тела частичного обновления (PATCH): поле не передано — не меняется, null не принимается; состояние тарифа — только переходами.
 *
 * @author Имя Фамилия <name@example.com>
 */
#[OA\Schema(
    schema: 'TariffUpdateRequest',
    properties: [
        new OA\Property(property: 'name', type: 'string', maxLength: 255, example: 'Стандарт+'),
        new OA\Property(property: 'grace_minutes', type: 'integer', maximum: TariffValidator::MAX_GRACE_MINUTES, minimum: 0, example: 20),
    ],
    type: 'object',
)]
final class UpdateRequest extends RouteIdRequest
{
    protected function bodyRules(): array
    {
        return [
            'name' => ['sometimes', 'string', 'max:255'],
            'grace_minutes' => ['sometimes', 'integer', 'min:0', 'max:' . TariffValidator::MAX_GRACE_MINUTES],
        ];
    }
}
