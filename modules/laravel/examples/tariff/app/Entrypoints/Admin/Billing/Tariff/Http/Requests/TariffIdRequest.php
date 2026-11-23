<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Billing\Tariff\Http\Requests;

use App\Core\Http\Requests\RouteIdRequest;

/**
 * Маршрут тарифа без тела: просмотр и переходы.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TariffIdRequest extends RouteIdRequest
{
    protected function bodyRules(): array
    {
        return [];
    }
}
