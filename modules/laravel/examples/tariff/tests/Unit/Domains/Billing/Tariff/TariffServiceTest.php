<?php

declare(strict_types=1);

namespace Tests\Unit\Domains\Billing\Tariff;

use App\Core\Exceptions\ValidationException;
use App\Domains\Billing\Tariff\DTO\TariffPatchDto;
use App\Domains\Billing\Tariff\Exceptions\TariffNotFoundException;
use App\Domains\Billing\Tariff\Services\TariffService;
use PHPUnit\Framework\TestCase;
use Tests\Fakes\InMemoryTariffRepository;
use Tests\Support\Fixtures;

/**
 * Чтение, правка и удаление со скоупом: чужой — как несуществующий, запись — после чтения со скоупом.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TariffServiceTest extends TestCase
{
    public function test_foreign_tariff_is_not_found(): void
    {
        $repository = new InMemoryTariffRepository();
        $repository->add(Fixtures::activeTariff(1, 3));

        $this->expectException(TariffNotFoundException::class);

        (new TariffService($repository))->getById(1, [4]);
    }

    public function test_empty_scope_sees_nothing_and_null_sees_all(): void
    {
        $repository = new InMemoryTariffRepository();
        $repository->add(Fixtures::activeTariff(1, 3));
        $service = new TariffService($repository);

        self::assertSame(1, $service->getById(1, null)->id);

        $this->expectException(TariffNotFoundException::class);
        $service->getById(1, []);
    }

    public function test_update_reads_in_scope_writes_by_id_and_rereads(): void
    {
        $repository = new InMemoryTariffRepository();
        $repository->add(Fixtures::activeTariff(1, 3));

        $updated = (new TariffService($repository))->update(1, [3], new TariffPatchDto('Новое', null));

        self::assertSame('Новое', $updated->name);
        self::assertSame(15, $updated->graceMinutes);
        self::assertSame(['getById:1', 'update:1', 'getById:1'], $repository->calls);
    }

    public function test_update_of_foreign_tariff_writes_nothing(): void
    {
        $repository = new InMemoryTariffRepository();
        $repository->add(Fixtures::activeTariff(1, 3));

        try {
            (new TariffService($repository))->update(1, [4], new TariffPatchDto('Новое', null));
            self::fail('foreign tariff must not be updated');
        } catch (TariffNotFoundException) {
            self::assertSame(['getById:1'], $repository->calls);
        }
    }

    public function test_invalid_patch_is_rejected_before_reading(): void
    {
        $repository = new InMemoryTariffRepository();

        try {
            (new TariffService($repository))->update(1, null, new TariffPatchDto(' ', null));
            self::fail('blank name must be rejected');
        } catch (ValidationException $e) {
            self::assertArrayHasKey('name', $e->fields);
            self::assertSame([], $repository->calls);
        }
    }

    public function test_delete_reads_in_scope_and_deletes_by_id(): void
    {
        $repository = new InMemoryTariffRepository();
        $repository->add(Fixtures::defaultTariff(1, 3));

        (new TariffService($repository))->delete(1, [3]);

        self::assertNull($repository->find(1));
        self::assertSame(['getById:1', 'delete:1'], $repository->calls);
    }

    public function test_delete_of_foreign_tariff_writes_nothing(): void
    {
        $repository = new InMemoryTariffRepository();
        $repository->add(Fixtures::activeTariff(1, 3));

        try {
            (new TariffService($repository))->delete(1, [4]);
            self::fail('foreign tariff must not be deleted');
        } catch (TariffNotFoundException) {
            self::assertSame(['getById:1'], $repository->calls);
            self::assertNotNull($repository->find(1));
        }
    }
}
