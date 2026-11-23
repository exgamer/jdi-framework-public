<?php

declare(strict_types=1);

namespace Tests\Unit\Workflows\Billing\Tariff;

use App\Common\Enums\CurrencyEnum;
use App\Core\Exceptions\ValidationException;
use App\Core\Http\Client\ExternalServiceUnavailableException;
use App\Domains\Billing\Tariff\DTO\NewTariffDto;
use App\Domains\Billing\Tariff\Entities\PriceLimit;
use App\Domains\Identity\Partner\Entities\Partner;
use App\Workflows\Billing\Tariff\CreateTariffWorkflow;
use PHPUnit\Framework\TestCase;
use Tests\Fakes\FakePriceLimitRepository;
use Tests\Fakes\InMemoryPartnerRepository;
use Tests\Fakes\InMemoryTariffRepository;
use Tests\Support\Fixtures;

/**
 * Создание тарифа: значения — до чтений, партнёр — до внешнего реестра, запись — последней.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class CreateTariffWorkflowTest extends TestCase
{
    private InMemoryTariffRepository $tariffs;

    private InMemoryPartnerRepository $partners;

    private FakePriceLimitRepository $priceLimits;

    protected function setUp(): void
    {
        $this->tariffs = new InMemoryTariffRepository();
        $this->partners = new InMemoryPartnerRepository();
        $this->priceLimits = new FakePriceLimitRepository();
        $this->partners->add(Fixtures::partner(3));
    }

    public function test_creates_active_not_default_tariff_after_checks(): void
    {
        $this->priceLimits->limit = new PriceLimit(3, 500);

        $tariff = $this->workflow()->execute(Fixtures::newTariff(3));

        self::assertSame(1, $tariff->id);
        self::assertTrue($tariff->isActive());
        self::assertFalse($tariff->isDefault());
        self::assertSame(['getById:3'], $this->partners->calls);
        self::assertSame([3], $this->priceLimits->calls);
        self::assertSame(['create'], $this->tariffs->calls);
    }

    public function test_invalid_values_are_rejected_before_any_read(): void
    {
        $this->assertFieldError(new NewTariffDto(3, ' ', CurrencyEnum::KZT, 0, 500), 'name');

        self::assertSame([], $this->partners->calls);
        self::assertSame([], $this->priceLimits->calls);
    }

    public function test_unknown_or_inactive_partner_is_field_error_without_registry_call(): void
    {
        $this->partners->add(new Partner(4, false, CurrencyEnum::KZT));

        $this->assertFieldError(Fixtures::newTariff(99), 'partner_id');
        $this->assertFieldError(Fixtures::newTariff(4), 'partner_id');

        self::assertSame([], $this->priceLimits->calls);
    }

    public function test_currency_other_than_partners_is_field_error(): void
    {
        $this->assertFieldError(new NewTariffDto(3, 'Стандарт', CurrencyEnum::USD, 0, 500), 'currency');
    }

    public function test_price_above_registry_limit_is_field_error(): void
    {
        $this->priceLimits->limit = new PriceLimit(3, 499);

        $this->assertFieldError(Fixtures::newTariff(3), 'price');

        self::assertSame([], $this->tariffs->calls);
    }

    public function test_registry_without_limit_does_not_restrict_price(): void
    {
        $tariff = $this->workflow()->execute(Fixtures::newTariff(3));

        self::assertSame(500, $tariff->price);
    }

    public function test_registry_failure_stops_without_write(): void
    {
        $this->priceLimits->error = new ExternalServiceUnavailableException('cityparking', 'down');

        try {
            $this->workflow()->execute(Fixtures::newTariff(3));
            self::fail('registry failure must stop the workflow');
        } catch (ExternalServiceUnavailableException) {
            self::assertSame([], $this->tariffs->calls);
        }
    }

    private function assertFieldError(NewTariffDto $dto, string $field): void
    {
        try {
            $this->workflow()->execute($dto);
            self::fail("{$field} must be rejected");
        } catch (ValidationException $e) {
            self::assertArrayHasKey($field, $e->fields);
        }
    }

    private function workflow(): CreateTariffWorkflow
    {
        return new CreateTariffWorkflow($this->tariffs, $this->partners, $this->priceLimits);
    }
}
