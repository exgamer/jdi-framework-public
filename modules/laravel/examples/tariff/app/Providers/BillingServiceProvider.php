<?php

declare(strict_types=1);

namespace App\Providers;

use App\Core\Config\RequiredConfig;
use App\Core\Http\Client\HttpClient;
use App\Core\Http\Client\HttpClientSettings;
use App\Domains\Billing\Tariff\Repositories\PriceLimitRepositoryInterface;
use App\Domains\Billing\Tariff\Repositories\TariffRepositoryInterface;
use App\Domains\Billing\Tariff\Services\TariffService;
use App\Domains\Billing\Tariff\Services\TariffServiceInterface;
use App\Domains\Billing\VatRate\Repositories\VatRateRepositoryInterface;
use App\Domains\Billing\VatRate\Services\VatRateService;
use App\Domains\Billing\VatRate\Services\VatRateServiceInterface;
use App\Infrastructure\Http\CityParking\PriceLimits\CityParkingPriceLimitsRepository;
use App\Infrastructure\Postgres\Billing\Tariff\Repositories\TariffRepository;
use App\Infrastructure\Postgres\Billing\VatRate\Repositories\VatRateRepository;
use Illuminate\Contracts\Foundation\Application;
use Illuminate\Http\Client\Factory;
use Illuminate\Support\ServiceProvider;

/**
 * Сборка домена billing: репозитории, сервисы тарифов и ставок НДС, клиент реестра лимитов cityparking.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class BillingServiceProvider extends ServiceProvider
{
    public function register(): void
    {
        $this->app->bind(TariffRepositoryInterface::class, TariffRepository::class);
        $this->app->bind(TariffServiceInterface::class, TariffService::class);
        $this->app->bind(VatRateRepositoryInterface::class, VatRateRepository::class);
        $this->app->bind(VatRateServiceInterface::class, VatRateService::class);
        $this->app->bind(PriceLimitRepositoryInterface::class, CityParkingPriceLimitsRepository::class);

        $this->app->when(CityParkingPriceLimitsRepository::class)
            ->needs(HttpClient::class)
            ->give(static function (Application $app): HttpClient {
                $config = $app->make(RequiredConfig::class);
                $settings = new HttpClientSettings(
                    service: CityParkingPriceLimitsRepository::SERVICE,
                    baseUrl: $config->url('services.cityparking.base_url'),
                    timeoutSeconds: $config->positiveInt('services.cityparking.timeout_seconds'),
                );
                $config->throwIfInvalid();

                return new HttpClient($app->make(Factory::class), $settings);
            });
    }
}
