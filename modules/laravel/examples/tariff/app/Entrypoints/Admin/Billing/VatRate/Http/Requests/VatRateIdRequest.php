<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Billing\VatRate\Http\Requests;

use App\Core\Http\Requests\RouteIdRequest;

/**
 * Маршрут ставки НДС без тела: просмотр.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class VatRateIdRequest extends RouteIdRequest
{
    protected function bodyRules(): array
    {
        return [];
    }
}
