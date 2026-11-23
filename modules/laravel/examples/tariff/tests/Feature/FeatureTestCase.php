<?php

declare(strict_types=1);

namespace Tests\Feature;

use App\Core\Database\TransactionManagerInterface;
use App\Domains\Billing\Tariff\Repositories\TariffRepositoryInterface;
use App\Domains\Identity\Admin\Entities\Admin;
use App\Domains\Identity\Admin\Repositories\AdminRepositoryInterface;
use App\Domains\Identity\Partner\Repositories\PartnerRepositoryInterface;
use App\Entrypoints\System\Health\Http\Controllers\HealthController;
use Tests\Fakes\FakeTransactionManager;
use Tests\Fakes\InMemoryAdminRepository;
use Tests\Fakes\InMemoryPartnerRepository;
use Tests\Fakes\InMemoryTariffRepository;
use Tests\Support\JwtTokens;
use Tests\TestCase;

/**
 * HTTP-сценарии через всё приложение (маршруты, guard, Gate, middleware, обработчик ошибок): хранилища — в памяти,
 * JWT — настоящий, подписан тестовым ключом; реестр лимитов — настоящий адаптер поверх Http::fake.
 *
 * @author Имя Фамилия <name@example.com>
 */
abstract class FeatureTestCase extends TestCase
{
    protected InMemoryTariffRepository $tariffs;

    protected InMemoryAdminRepository $admins;

    protected InMemoryPartnerRepository $partners;

    protected function setUp(): void
    {
        parent::setUp();

        $this->tariffs = new InMemoryTariffRepository();
        $this->admins = new InMemoryAdminRepository();
        $this->partners = new InMemoryPartnerRepository();
        $this->app->instance(TariffRepositoryInterface::class, $this->tariffs);
        $this->app->instance(AdminRepositoryInterface::class, $this->admins);
        $this->app->instance(PartnerRepositoryInterface::class, $this->partners);
        $this->app->instance(TransactionManagerInterface::class, new FakeTransactionManager());
        $this->app->when(HealthController::class)->needs('$probes')->give([]);
    }

    /**
     * Заголовки запроса администратора: он заводится в хранилище, токен подписан тестовым ключом.
     *
     * @return array<string, string>
     */
    protected function authHeaders(Admin $admin): array
    {
        $this->admins->add($admin);

        return ['Authorization' => 'Bearer ' . JwtTokens::admin($admin->id), 'Accept' => 'application/json'];
    }
}
