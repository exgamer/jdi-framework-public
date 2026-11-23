<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Billing\Tariff\Repositories;

use App\Domains\Billing\Tariff\DTO\TariffPageDto;
use App\Domains\Billing\Tariff\DTO\TariffPatchDto;
use App\Domains\Billing\Tariff\DTO\TariffSearchDto;
use App\Domains\Billing\Tariff\Entities\Tariff;
use App\Domains\Billing\Tariff\Repositories\TariffRepositoryInterface;
use App\Infrastructure\Postgres\Billing\Tariff\Mappers\TariffMapper;
use App\Infrastructure\Postgres\Billing\Tariff\Models\TariffModel;
use Carbon\CarbonImmutable;
use Illuminate\Database\QueryException;

/**
 * Тарифы в billing.tariffs: один запрос на метод, скоуп партнёров — в WHERE, переходы — условным UPDATE; удалённые
 * (SoftDeletes модели) запросы не видят.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TariffRepository implements TariffRepositoryInterface
{
    /** Один тариф по умолчанию на партнёра (миграция create_tariffs_table) */
    private const DEFAULT_TARIFF_UNIQUE_INDEX = 'tariffs_partner_id_default_unique';

    private const UNIQUE_VIOLATION_CODE = '23505';

    public function getById(int $id, ?array $partnerIds): ?Tariff
    {
        $query = TariffModel::query()->whereKey($id);

        if ($partnerIds !== null) {
            $query->whereIn('partner_id', $partnerIds);
        }

        $model = $query->first();

        return $model === null ? null : TariffMapper::toEntity($model);
    }

    public function getDefaultByPartnerId(int $partnerId): ?Tariff
    {
        $model = TariffModel::query()
            ->where('partner_id', $partnerId)
            ->where('is_default', true)
            ->first();

        return $model === null ? null : TariffMapper::toEntity($model);
    }

    public function getIdsInScope(array $ids, ?array $partnerIds): array
    {
        $query = TariffModel::query()->whereKey($ids);

        if ($partnerIds !== null) {
            $query->whereIn('partner_id', $partnerIds);
        }

        /** @var list<int> */
        return $query->pluck('id')->all();
    }

    public function paginate(TariffSearchDto $search): TariffPageDto
    {
        $query = TariffModel::query();

        if ($search->partnerIds !== null) {
            $query->whereIn('partner_id', $search->partnerIds);
        }

        if ($search->partnerId !== null) {
            $query->where('partner_id', $search->partnerId);
        }

        $paginator = $query
            ->orderByDesc('id')
            ->paginate(
                perPage: $search->perPage,
                columns: ['id', 'partner_id', 'name', 'currency', 'grace_minutes', 'price', 'is_default', 'is_active'],
                page: $search->page,
            );

        $items = [];
        foreach ($paginator->items() as $model) {
            $items[] = TariffMapper::toEntity($model);
        }

        return new TariffPageDto($items, $paginator->total());
    }

    public function create(Tariff $tariff): Tariff
    {
        $model = new TariffModel();
        $model->fill([
            'partner_id' => $tariff->partnerId,
            'name' => $tariff->name,
            'currency' => $tariff->currency,
            'grace_minutes' => $tariff->graceMinutes,
            'price' => $tariff->price,
        ]);
        $model->is_default = $tariff->isDefault();
        $model->is_active = $tariff->isActive();
        $model->save();

        return TariffMapper::toEntity($model);
    }

    public function update(int $id, TariffPatchDto $patch): bool
    {
        $columns = [];
        if ($patch->name !== null) {
            $columns['name'] = $patch->name;
        }

        if ($patch->graceMinutes !== null) {
            $columns['grace_minutes'] = $patch->graceMinutes;
        }

        // Пустой патч тоже идёт в БД: ответ «нет такого тарифа» и updated_at — те же, что у непустого
        $updated = TariffModel::query()
            ->whereKey($id)
            ->update($columns);

        return $updated > 0;
    }

    public function makeDefault(int $id): bool
    {
        try {
            $updated = TariffModel::query()
                ->whereKey($id)
                ->where('is_active', true)
                ->where('is_default', false)
                ->update(['is_default' => true]);
        } catch (QueryException $e) {
            if ($this->isUniqueViolation($e, self::DEFAULT_TARIFF_UNIQUE_INDEX)) {
                return false;
            }

            throw $e;
        }

        return $updated > 0;
    }

    public function unsetDefault(int $id): bool
    {
        $updated = TariffModel::query()
            ->whereKey($id)
            ->where('is_default', true)
            ->update(['is_default' => false]);

        return $updated > 0;
    }

    public function deactivate(int $id): bool
    {
        $updated = TariffModel::query()
            ->whereKey($id)
            ->where('is_active', true)
            ->update([
                'is_active' => false,
                'is_default' => false,
            ]);

        return $updated > 0;
    }

    public function deactivateMany(array $ids, ?array $partnerIds): int
    {
        // Скоуп — и в самом UPDATE: проверка до записи не защищает от параллельной смены партнёра
        $query = TariffModel::query()
            ->whereKey($ids)
            ->where('is_active', true);

        if ($partnerIds !== null) {
            $query->whereIn('partner_id', $partnerIds);
        }

        return $query->update([
                'is_active' => false,
                'is_default' => false,
            ]);
    }

    public function delete(int $id): bool
    {
        // Не delete() модели: тот ставит только deleted_at, а флаг «по умолчанию» у удалённого занял бы уникальный индекс
        $deleted = TariffModel::query()
            ->whereKey($id)
            ->update([
                'deleted_at' => CarbonImmutable::now(),
                'is_default' => false,
            ]);

        return $deleted > 0;
    }

    private function isUniqueViolation(QueryException $e, string $index): bool
    {
        return (string) $e->getCode() === self::UNIQUE_VIOLATION_CODE
            && str_contains($e->getMessage(), "\"{$index}\"");
    }
}
