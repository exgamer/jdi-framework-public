<?php

declare(strict_types=1);

namespace App\Infrastructure\Http\CityParking\PriceLimits;

use App\Core\Http\Client\ExternalServiceErrorException;
use App\Core\Http\Client\ExternalServiceException;
use App\Core\Http\Client\HttpClient;
use App\Domains\Billing\Tariff\Entities\PriceLimit;
use App\Domains\Billing\Tariff\Repositories\PriceLimitRepositoryInterface;
use Symfony\Component\HttpFoundation\Response;

/**
 * Лимиты цен реестра cityparking: эндпоинт и разбор ответа `{"data": {"partner_id", "max_price"}}`.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class CityParkingPriceLimitsRepository implements PriceLimitRepositoryInterface
{
    /** Имя сервиса в ошибках и настройках клиента */
    public const SERVICE = 'cityparking';

    public function __construct(
        private readonly HttpClient $client,
    ) {
    }

    /**
     * @throws ExternalServiceException
     */
    public function getByPartnerId(int $partnerId): ?PriceLimit
    {
        try {
            $response = $this->client->getJson("/api/v1/partners/{$partnerId}/price-limit");
        } catch (ExternalServiceErrorException $e) {
            // 404 — реестр не ограничивает цену партнёра
            if ($e->status === Response::HTTP_NOT_FOUND) {
                return null;
            }

            throw $e;
        }

        $data = $response['data'] ?? null;
        $responsePartnerId = is_array($data) ? ($data['partner_id'] ?? null) : null;
        $maxPrice = is_array($data) ? ($data['max_price'] ?? null) : null;
        if (! is_int($responsePartnerId) || ! is_int($maxPrice)) {
            throw new ExternalServiceErrorException(self::SERVICE, null, self::SERVICE . ": price limit of partner {$partnerId} has no data.partner_id or data.max_price");
        }

        return new PriceLimit($responsePartnerId, $maxPrice);
    }
}
