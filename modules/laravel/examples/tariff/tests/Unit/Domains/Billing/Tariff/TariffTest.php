<?php

declare(strict_types=1);

namespace Tests\Unit\Domains\Billing\Tariff;

use App\Domains\Billing\Tariff\Entities\Tariff;
use App\Domains\Billing\Tariff\Exceptions\TariffInactiveException;
use PHPUnit\Framework\TestCase;
use Tests\Support\Fixtures;

/**
 * Состояние тарифа: начальное задаёт create(), переходы — только из активного.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TariffTest extends TestCase
{
    public function test_new_tariff_is_active_and_not_default(): void
    {
        $tariff = Tariff::create(Fixtures::newTariff(3));

        self::assertNull($tariff->id);
        self::assertTrue($tariff->isActive());
        self::assertFalse($tariff->isDefault());
    }

    public function test_make_default_sets_flag_on_active(): void
    {
        $tariff = Fixtures::activeTariff(1, 3);

        $tariff->makeDefault();

        self::assertTrue($tariff->isDefault());
    }

    public function test_deactivate_drops_default_flag(): void
    {
        $tariff = Fixtures::defaultTariff(1, 3);

        $tariff->deactivate();

        self::assertFalse($tariff->isActive());
        self::assertFalse($tariff->isDefault());
    }

    public function test_inactive_tariff_rejects_transitions_without_state_change(): void
    {
        foreach (['makeDefault', 'deactivate'] as $transition) {
            $tariff = Fixtures::inactiveTariff(1, 3);
            try {
                $tariff->{$transition}();
                self::fail("{$transition}: transition of inactive tariff must fail");
            } catch (TariffInactiveException) {
                self::assertFalse($tariff->isDefault());
                self::assertFalse($tariff->isActive());
            }
        }
    }
}
