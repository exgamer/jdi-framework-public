<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Billing\Tariff\Http\Requests;

use App\Common\Enums\CurrencyEnum;
use App\Core\Http\Requests\ApiRequest;
use App\Domains\Billing\Tariff\Validators\TariffValidator;
use Illuminate\Validation\Rule;
use OpenApi\Attributes as OA;

/**
 * Формат тела создания тарифа.
 *
 * @author Имя Фамилия <name@example.com>
 */
#[OA\Schema(
    schema: 'TariffCreateRequest',
    required: ['partner_id', 'name', 'currency', 'grace_minutes', 'price'],
    properties: [
        new OA\Property(property: 'partner_id', description: 'Партнёр из доступных администратору', type: 'integer', minimum: 1, example: 3),
        new OA\Property(property: 'name', type: 'string', maxLength: 255, example: 'Стандарт'),
        new OA\Property(property: 'currency', description: 'Валюта партнёра', type: 'string', enum: CurrencyEnum::class, example: 'KZT'),
        new OA\Property(property: 'grace_minutes', description: 'Доп. время на выезд после оплаты, минуты; 0 — отключено', type: 'integer', maximum: TariffValidator::MAX_GRACE_MINUTES, minimum: 0, example: 15),
        new OA\Property(property: 'price', description: 'Цена часа в минимальных единицах валюты; не выше лимита реестра', type: 'integer', maximum: CreateRequest::MAX_PRICE, minimum: 1, example: 50000),
    ],
    type: 'object',
)]
final class CreateRequest extends ApiRequest
{
    public const MAX_PRICE = 100_000_000;

    /**
     * @return array<string, mixed>
     */
    public function rules(): array
    {
        return [
            'partner_id' => ['required', ...self::idRules()],
            'name' => ['required', 'string', 'max:255'],
            'currency' => ['required', 'string', Rule::enum(CurrencyEnum::class)],
            'grace_minutes' => ['required', 'integer', 'min:0', 'max:' . TariffValidator::MAX_GRACE_MINUTES],
            'price' => ['required', 'integer', 'min:1', 'max:' . self::MAX_PRICE],
        ];
    }
}
