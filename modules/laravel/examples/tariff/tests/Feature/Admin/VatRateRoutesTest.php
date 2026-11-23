<?php

declare(strict_types=1);

namespace Tests\Feature\Admin;

use App\Domains\Billing\VatRate\Entities\VatRate;
use App\Domains\Billing\VatRate\Repositories\VatRateRepositoryInterface;
use App\Entrypoints\Admin\Enums\AdminPermissionEnum;
use Tests\Fakes\InMemoryVatRateRepository;
use Tests\Feature\FeatureTestCase;
use Tests\Support\Fixtures;

/**
 * Админка ставок НДС: права, коды ответов и формат ответа.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class VatRateRoutesTest extends FeatureTestCase
{
    private const ALL = [AdminPermissionEnum::VAT_RATES_VIEW->value, AdminPermissionEnum::VAT_RATES_CREATE->value];

    private InMemoryVatRateRepository $vatRates;

    protected function setUp(): void
    {
        parent::setUp();

        $this->vatRates = new InMemoryVatRateRepository();
        $this->app->instance(VatRateRepositoryInterface::class, $this->vatRates);
        $this->vatRates->add(new VatRate(id: 1, name: 'Стандартная', percent: 12));
    }

    public function test_view_returns_vat_rate(): void
    {
        $this->getJson('/admin/v1/vat-rates/1', $this->authHeaders(Fixtures::admin(7, self::ALL, [])))
            ->assertOk()
            ->assertExactJson(['data' => ['id' => 1, 'name' => 'Стандартная', 'percent' => 12]]);
    }

    public function test_missing_is_404(): void
    {
        $this->getJson('/admin/v1/vat-rates/2', $this->authHeaders(Fixtures::admin(7, self::ALL, [])))
            ->assertNotFound();
    }

    public function test_without_permission_is_403(): void
    {
        $this->getJson('/admin/v1/vat-rates/1', $this->authHeaders(Fixtures::admin(7, [], [])))
            ->assertForbidden();
    }

    public function test_create_returns_201(): void
    {
        $this->postJson('/admin/v1/vat-rates', ['name' => 'Нулевая', 'percent' => 0], $this->authHeaders(Fixtures::admin(7, self::ALL, [])))
            ->assertCreated()
            ->assertJsonPath('data.id', 2)
            ->assertJsonPath('data.percent', 0);
    }

    public function test_create_format_errors_are_422_by_field(): void
    {
        $this->postJson('/admin/v1/vat-rates', ['name' => str_repeat('я', 256), 'percent' => 101], $this->authHeaders(Fixtures::admin(7, self::ALL, [])))
            ->assertUnprocessable()
            ->assertJsonStructure(['error' => ['fields' => ['name', 'percent']]]);
        self::assertSame([], $this->vatRates->calls);
    }
}
