<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\Repositories;

use App\Domains\Billing\Tariff\DTO\TariffPageDto;
use App\Domains\Billing\Tariff\DTO\TariffPatchDto;
use App\Domains\Billing\Tariff\DTO\TariffSearchDto;
use App\Domains\Billing\Tariff\Entities\Tariff;

/**
 * Тарифы в хранилище; не найден — null. Переходы — условным UPDATE: false — строка уже не в исходном состоянии.
 *
 * @author Имя Фамилия <name@example.com>
 */
interface TariffRepositoryInterface
{
    /**
     * Тариф в границах скоупа; чужой — null, как несуществующий.
     *
     * @param ?list<int> $partnerIds null — без ограничения, пустой — ни одного
     */
    public function getById(int $id, ?array $partnerIds): ?Tariff;

    public function getDefaultByPartnerId(int $partnerId): ?Tariff;

    /**
     * Из переданных id — те, что есть в границах скоупа, одним запросом.
     *
     * @param list<int> $ids
     * @param ?list<int> $partnerIds null — без ограничения, пустой — ни одного
     *
     * @return list<int>
     */
    public function getIdsInScope(array $ids, ?array $partnerIds): array;

    /**
     * Страница по фильтру, новые первыми.
     */
    public function paginate(TariffSearchDto $search): TariffPageDto;

    /**
     * Сохранённый тариф с id.
     */
    public function create(Tariff $tariff): Tariff;

    /**
     * Не переданное поле патча остаётся прежним; false — тарифа нет.
     */
    public function update(int $id, TariffPatchDto $patch): bool;

    /**
     * Переход «по умолчанию» (активный и ещё не по умолчанию); false — состояние сменилось или у партнёра уже есть тариф по умолчанию.
     */
    public function makeDefault(int $id): bool;

    /**
     * Снять флаг «по умолчанию»; false — флаг уже снят.
     */
    public function unsetDefault(int $id): bool;

    /**
     * Переход «отключён» (активный); false — уже отключён.
     */
    public function deactivate(int $id): bool;

    /**
     * Переход «отключён» для набора id одним условным UPDATE (только активные в границах скоупа — скоуп и в самом UPDATE:
     * тариф, перенесённый к чужому партнёру между проверкой и записью, не меняется; флаг «по умолчанию» снимается);
     * возвращает число изменённых.
     *
     * @param list<int> $ids
     * @param ?list<int> $partnerIds null — без ограничения
     */
    public function deactivateMany(array $ids, ?array $partnerIds): int;

    /**
     * Мягкое удаление: deleted_at и снятый флаг «по умолчанию» одним UPDATE; false — тарифа нет или уже удалён.
     */
    public function delete(int $id): bool;
}
