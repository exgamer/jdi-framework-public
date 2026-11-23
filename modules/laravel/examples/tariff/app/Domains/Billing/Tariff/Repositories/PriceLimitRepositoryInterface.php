<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\Repositories;

use App\Core\Http\Client\ExternalServiceException;
use App\Domains\Billing\Tariff\Entities\PriceLimit;

/**
 * Лимиты цен партнёров из внешнего реестра.
 *
 * @author Имя Фамилия <name@example.com>
 */
interface PriceLimitRepositoryInterface
{
    /**
     * null — реестр не ограничивает цену партнёра.
     *
     * @throws ExternalServiceException
     */
    public function getByPartnerId(int $partnerId): ?PriceLimit;
}
