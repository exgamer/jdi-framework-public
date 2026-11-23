<?php

declare(strict_types=1);

namespace Tests\Unit\Domains\Billing\Tariff;

use App\Core\Exceptions\ValidationException;
use App\Domains\Billing\Tariff\Commands\DeactivateTariffsCommand;
use PHPUnit\Framework\TestCase;
use Tests\Fakes\InMemoryTariffRepository;
use Tests\Support\Fixtures;

/**
 * Отключение выбранных: id ищутся в скоупе одним запросом, не найденный или чужой — 422 по ids без записи; найдены
 * все — один UPDATE, уже отключённые не меняются.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class DeactivateTariffsCommandTest extends TestCase
{
    public function test_found_tariffs_are_deactivated_in_one_write(): void
    {
        $repository = new InMemoryTariffRepository();
        $repository->add(Fixtures::defaultTariff(1, 3));
        $repository->add(Fixtures::inactiveTariff(2, 3));

        $changed = (new DeactivateTariffsCommand($repository))->execute([1, 2], [3]);

        self::assertSame(1, $changed);
        self::assertFalse($repository->find(1)?->isActive());
        self::assertFalse($repository->find(1)->isDefault());
        self::assertSame(['getIdsInScope:1,2', 'deactivateMany:1,2'], $repository->calls);
    }

    public function test_missing_or_foreign_tariff_is_422_without_write(): void
    {
        $repository = new InMemoryTariffRepository();
        $repository->add(Fixtures::activeTariff(1, 3));
        $repository->add(Fixtures::activeTariff(2, 4));

        try {
            (new DeactivateTariffsCommand($repository))->execute([1, 2, 9], [3]);
            self::fail('foreign and missing tariffs must be rejected');
        } catch (ValidationException $e) {
            self::assertSame(['ids' => 'тарифы не найдены: 2, 9'], $e->fields);
            self::assertSame(['getIdsInScope:1,2,9'], $repository->calls);
            self::assertTrue($repository->find(1)?->isActive());
        }
    }
}
