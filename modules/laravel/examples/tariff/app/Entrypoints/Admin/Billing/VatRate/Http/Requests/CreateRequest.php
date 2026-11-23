<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Billing\VatRate\Http\Requests;

use App\Core\Http\Requests\ApiRequest;
use App\Domains\Billing\VatRate\Validators\VatRateValidator;
use OpenApi\Attributes as OA;

/**
 * Формат тела создания ставки НДС.
 *
 * @author Имя Фамилия <name@example.com>
 */
#[OA\Schema(
    schema: 'VatRateCreateRequest',
    required: ['name', 'percent'],
    properties: [
        new OA\Property(property: 'name', type: 'string', maxLength: 255, example: 'Стандартная'),
        new OA\Property(property: 'percent', description: 'Ставка в целых процентах', type: 'integer', maximum: VatRateValidator::MAX_PERCENT, minimum: 0, example: 12),
    ],
    type: 'object',
)]
final class CreateRequest extends ApiRequest
{
    /**
     * @return array<string, mixed>
     */
    public function rules(): array
    {
        return [
            'name' => ['required', 'string', 'max:255'],
            'percent' => ['required', 'integer', 'min:0', 'max:' . VatRateValidator::MAX_PERCENT],
        ];
    }
}
