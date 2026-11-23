<?php

declare(strict_types=1);

namespace Tests\Unit\Infrastructure\Http;

use App\Core\Http\Client\ExternalServiceErrorException;
use App\Domains\Billing\Tariff\Repositories\PriceLimitRepositoryInterface;
use Illuminate\Http\Client\Request;
use Illuminate\Support\Facades\Http;
use Tests\TestCase;

/**
 * Адаптер реестра cityparking: эндпоинт, 404 — лимит не задан, ответ без полей — ошибка внешнего сервиса.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class CityParkingPriceLimitsRepositoryTest extends TestCase
{
    public function test_reads_limit_of_partner(): void
    {
        Http::fake(['cityparking.test/api/v1/partners/3/price-limit' => Http::response(['data' => ['partner_id' => 3, 'max_price' => 700]])]);

        $limit = $this->app->make(PriceLimitRepositoryInterface::class)->getByPartnerId(3);

        self::assertSame(700, $limit?->maxPrice);
        Http::assertSent(static fn (Request $request): bool => $request->url() === 'http://cityparking.test/api/v1/partners/3/price-limit');
    }

    public function test_not_found_means_no_limit(): void
    {
        Http::fake(['*' => Http::response(['error' => 'not found'], 404)]);

        self::assertNull($this->app->make(PriceLimitRepositoryInterface::class)->getByPartnerId(3));
    }

    public function test_response_without_fields_is_external_error(): void
    {
        Http::fake(['*' => Http::response(['data' => ['partner_id' => 3]])]);

        $this->expectException(ExternalServiceErrorException::class);

        $this->app->make(PriceLimitRepositoryInterface::class)->getByPartnerId(3);
    }
}
