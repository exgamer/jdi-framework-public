<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Http;

use App\Core\Exceptions\ServerConfigurationException;
use App\Entrypoints\Admin\Enums\RequestAttributeEnum;
use Illuminate\Http\Request;

/**
 * Контекст запроса админки, который положили её middleware.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class AdminRequestContext
{
    /**
     * Партнёры администратора: null — без ограничения (super-admin), пустой — ни одного.
     *
     * @return ?list<int>
     *
     * @throws ServerConfigurationException маршрут без resolve.admin.partners — 500, не «без ограничения»
     */
    public static function partnerIds(Request $request): ?array
    {
        if (! $request->attributes->has(RequestAttributeEnum::PARTNER_IDS->value)) {
            throw new ServerConfigurationException('admin partner scope is not on the request, resolve.admin.partners is missing on the route');
        }

        /** @var ?list<int> */
        return $request->attributes->get(RequestAttributeEnum::PARTNER_IDS->value);
    }
}
