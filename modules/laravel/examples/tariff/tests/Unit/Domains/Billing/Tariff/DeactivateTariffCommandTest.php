<?php

declare(strict_types=1);

namespace Tests\Unit\Domains\Billing\Tariff;

use App\Domains\Billing\Tariff\Commands\DeactivateTariffCommand;
use App\Domains\Billing\Tariff\Exceptions\TariffInactiveException;
use App\Domains\Billing\Tariff\Exceptions\TariffNotFoundException;
use PHPUnit\Framework\TestCase;
use Tests\Fakes\InMemoryTariffRepository;
use Tests\Support\Fixtures;

/**
 * Отключение: только активный, флаг «по умолчанию» снимается вместе с ним.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class DeactivateTariffCommandTest extends TestCase
{
    public function test_default_tariff_is_deactivated_and_loses_flag(): void
    {
        $repository = new InMemoryTariffRepository();
        $repository->add(Fixtures::defaultTariff(1, 3));

        $tariff = (new DeactivateTariffCommand($repository))->execute(1, [3]);

        self::assertFalse($tariff->isActive());
        self::assertFalse($tariff->isDefault());
        self::assertFalse($repository->find(1)?->isActive());
    }

    public function test_inactive_tariff_is_rejected_without_write(): void
    {
        $repository = new InMemoryTariffRepository();
        $repository->add(Fixtures::inactiveTariff(1, 3));

        try {
            (new DeactivateTariffCommand($repository))->execute(1, null);
            self::fail('inactive tariff must be rejected');
        } catch (TariffInactiveException) {
            self::assertSame(['getById:1'], $repository->calls);
        }
    }

    public function test_foreign_tariff_is_not_found(): void
    {
        $repository = new InMemoryTariffRepository();
        $repository->add(Fixtures::activeTariff(1, 3));

        $this->expectException(TariffNotFoundException::class);

        (new DeactivateTariffCommand($repository))->execute(1, []);
    }
}
