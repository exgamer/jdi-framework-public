<?php

declare(strict_types=1);

namespace Tests\Integration;

use App\Common\Enums\CurrencyEnum;
use App\Domains\Billing\Tariff\DTO\TariffPatchDto;
use App\Domains\Billing\Tariff\DTO\TariffSearchDto;
use App\Domains\Billing\Tariff\Entities\Tariff;
use App\Infrastructure\Postgres\Billing\Tariff\Repositories\TariffRepository;
use Illuminate\Support\Facades\DB;
use Tests\Support\Fixtures;

/**
 * Запросы тарифов: скоуп в WHERE, страница новыми первыми, условные переходы, уникальный индекс тарифа по умолчанию,
 * поиск списка id в скоупе, массовое отключение, мягкое удаление.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TariffRepositoryTest extends PostgresTestCase
{
    private TariffRepository $repository;

    protected function setUp(): void
    {
        parent::setUp();

        DB::table('identity.partners')->insert([['id' => 3, 'currency' => 'KZT'], ['id' => 4, 'currency' => 'KZT']]);
        $this->repository = new TariffRepository();
    }

    public function test_create_returns_stored_tariff_with_state(): void
    {
        $created = $this->repository->create(Tariff::create(Fixtures::newTariff(3)));

        self::assertNotNull($created->id);
        $stored = $this->repository->getById($created->id, [3]);
        self::assertSame(CurrencyEnum::KZT, $stored?->currency);
        self::assertTrue($stored->isActive());
        self::assertFalse($stored->isDefault());
    }

    public function test_scope_filters_reads(): void
    {
        $tariff = $this->repository->create(Tariff::create(Fixtures::newTariff(3)));

        self::assertNotNull($this->repository->getById((int) $tariff->id, null));
        self::assertNull($this->repository->getById((int) $tariff->id, [4]));
        self::assertNull($this->repository->getById((int) $tariff->id, []));
    }

    public function test_paginate_is_newest_first_within_scope(): void
    {
        foreach ([3, 4, 3, 3] as $partnerId) {
            $this->repository->create(Tariff::create(Fixtures::newTariff($partnerId)));
        }

        $page = $this->repository->paginate(new TariffSearchDto(partnerId: null, partnerIds: [3], page: 1, perPage: 2));

        self::assertSame(3, $page->total);
        self::assertSame([4, 3], array_map(static fn (Tariff $tariff): ?int => $tariff->id, $page->items));
    }

    public function test_update_changes_only_passed_fields(): void
    {
        $tariff = $this->repository->create(Tariff::create(Fixtures::newTariff(3)));

        self::assertTrue($this->repository->update((int) $tariff->id, new TariffPatchDto('Ночной', null)));
        self::assertFalse($this->repository->update(999, new TariffPatchDto('Ночной', null)));

        $stored = $this->repository->getById((int) $tariff->id, null);
        self::assertSame('Ночной', $stored?->name);
        self::assertSame(15, $stored->graceMinutes);
    }

    public function test_second_default_of_partner_is_refused_by_unique_index(): void
    {
        $first = (int) $this->repository->create(Tariff::create(Fixtures::newTariff(3)))->id;
        $second = (int) $this->repository->create(Tariff::create(Fixtures::newTariff(3)))->id;

        self::assertTrue($this->repository->makeDefault($first));
        self::assertFalse($this->repository->makeDefault($first), 'already default');
        self::assertFalse($this->repository->makeDefault($second), 'unique index of default tariff');
        self::assertSame($first, $this->repository->getDefaultByPartnerId(3)?->id);
    }

    public function test_transitions_are_conditional(): void
    {
        $id = (int) $this->repository->create(Tariff::create(Fixtures::newTariff(3)))->id;
        $this->repository->makeDefault($id);

        self::assertTrue($this->repository->deactivate($id));
        self::assertFalse($this->repository->deactivate($id));
        self::assertFalse($this->repository->makeDefault($id));
        self::assertFalse($this->repository->unsetDefault($id), 'deactivation dropped the flag');
    }

    public function test_ids_are_found_only_in_scope(): void
    {
        $own = (int) $this->repository->create(Tariff::create(Fixtures::newTariff(3)))->id;
        $foreign = (int) $this->repository->create(Tariff::create(Fixtures::newTariff(4)))->id;

        self::assertSame([$own], $this->repository->getIdsInScope([$own, $foreign, 999], [3]));
        self::assertSame([], $this->repository->getIdsInScope([$own], []));
        self::assertCount(2, $this->repository->getIdsInScope([$own, $foreign], null));
    }

    public function test_deactivate_many_changes_only_active_and_drops_default_flag(): void
    {
        $default = (int) $this->repository->create(Tariff::create(Fixtures::newTariff(3)))->id;
        $inactive = (int) $this->repository->create(Tariff::create(Fixtures::newTariff(3)))->id;
        $this->repository->makeDefault($default);
        $this->repository->deactivate($inactive);

        self::assertSame(1, $this->repository->deactivateMany([$default, $inactive], null));
        self::assertFalse($this->repository->getById($default, null)?->isDefault());
    }

    public function test_deactivate_many_skips_tariff_outside_scope(): void
    {
        // Тариф перенесён к чужому партнёру между проверкой и записью: скоуп в UPDATE его не меняет
        $moved = (int) $this->repository->create(Tariff::create(Fixtures::newTariff(4)))->id;

        self::assertSame(0, $this->repository->deactivateMany([$moved], [3]));
        self::assertTrue($this->repository->getById($moved, null)?->isActive());
    }

    public function test_soft_delete_hides_tariff_and_frees_default_index(): void
    {
        $default = (int) $this->repository->create(Tariff::create(Fixtures::newTariff(3)))->id;
        $next = (int) $this->repository->create(Tariff::create(Fixtures::newTariff(3)))->id;
        $this->repository->makeDefault($default);

        self::assertTrue($this->repository->delete($default));
        self::assertFalse($this->repository->delete($default), 'already deleted');
        self::assertNull($this->repository->getById($default, null));
        self::assertSame([$next], $this->repository->getIdsInScope([$default, $next], null));
        self::assertNotNull(DB::table('billing.tariffs')->where('id', $default)->value('deleted_at'), 'row stays for history');
        self::assertTrue($this->repository->makeDefault($next), 'deleted tariff lost its default flag');
    }
}
