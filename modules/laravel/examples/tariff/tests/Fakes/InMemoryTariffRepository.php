<?php

declare(strict_types=1);

namespace Tests\Fakes;

use App\Domains\Billing\Tariff\DTO\TariffPageDto;
use App\Domains\Billing\Tariff\DTO\TariffPatchDto;
use App\Domains\Billing\Tariff\DTO\TariffSearchDto;
use App\Domains\Billing\Tariff\Entities\Tariff;
use App\Domains\Billing\Tariff\Repositories\TariffRepositoryInterface;

/**
 * Тарифы в памяти с той же семантикой, что у Postgres-репозитория: скоуп, условные переходы, один тариф по умолчанию
 * на партнёра; удалённый тариф (мягкое удаление) из чтений пропадает. `$calls` — журнал вызовов для проверки порядка шагов.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class InMemoryTariffRepository implements TariffRepositoryInterface
{
    /** @var array<int, Tariff> */
    private array $rows = [];

    /** @var list<string> */
    public array $calls = [];

    private int $nextId = 1;

    public function add(Tariff $tariff): Tariff
    {
        $id = $tariff->id ?? $this->nextId;
        $this->nextId = max($this->nextId, $id + 1);
        $stored = $this->copy($tariff, $id, $tariff->isDefault(), $tariff->isActive());
        $this->rows[$id] = $stored;

        return $stored;
    }

    public function find(int $id): ?Tariff
    {
        return $this->rows[$id] ?? null;
    }

    public function getById(int $id, ?array $partnerIds): ?Tariff
    {
        $this->calls[] = "getById:{$id}";
        $row = $this->rows[$id] ?? null;
        if ($row === null || ($partnerIds !== null && ! in_array($row->partnerId, $partnerIds, true))) {
            return null;
        }

        return $this->copy($row, $id, $row->isDefault(), $row->isActive());
    }

    public function getDefaultByPartnerId(int $partnerId): ?Tariff
    {
        $this->calls[] = "getDefaultByPartnerId:{$partnerId}";
        foreach ($this->rows as $id => $row) {
            if ($row->partnerId === $partnerId && $row->isDefault()) {
                return $this->copy($row, $id, true, $row->isActive());
            }
        }

        return null;
    }

    public function getIdsInScope(array $ids, ?array $partnerIds): array
    {
        $this->calls[] = 'getIdsInScope:' . implode(',', $ids);
        $found = [];
        foreach ($ids as $id) {
            $row = $this->rows[$id] ?? null;
            if ($row !== null && ($partnerIds === null || in_array($row->partnerId, $partnerIds, true))) {
                $found[] = $id;
            }
        }

        return $found;
    }

    public function paginate(TariffSearchDto $search): TariffPageDto
    {
        $this->calls[] = 'paginate';
        $matched = [];
        foreach ($this->rows as $row) {
            if ($search->partnerIds !== null && ! in_array($row->partnerId, $search->partnerIds, true)) {
                continue;
            }

            if ($search->partnerId !== null && $row->partnerId !== $search->partnerId) {
                continue;
            }

            $matched[] = $row;
        }

        usort($matched, static fn (Tariff $a, Tariff $b): int => $b->id <=> $a->id);

        return new TariffPageDto(array_slice($matched, ($search->page - 1) * $search->perPage, $search->perPage), count($matched));
    }

    public function create(Tariff $tariff): Tariff
    {
        $this->calls[] = 'create';

        return $this->add($tariff);
    }

    public function update(int $id, TariffPatchDto $patch): bool
    {
        $this->calls[] = "update:{$id}";
        $row = $this->rows[$id] ?? null;
        if ($row === null) {
            return false;
        }

        $this->rows[$id] = new Tariff(
            id: $id,
            partnerId: $row->partnerId,
            name: $patch->name ?? $row->name,
            currency: $row->currency,
            graceMinutes: $patch->graceMinutes ?? $row->graceMinutes,
            price: $row->price,
            isDefault: $row->isDefault(),
            isActive: $row->isActive(),
        );

        return true;
    }

    public function makeDefault(int $id): bool
    {
        $this->calls[] = "makeDefault:{$id}";
        $row = $this->rows[$id] ?? null;
        if ($row === null || ! $row->isActive() || $row->isDefault() || $this->getDefaultByPartnerIdSilently($row->partnerId) !== null) {
            return false;
        }

        $this->rows[$id] = $this->copy($row, $id, true, true);

        return true;
    }

    public function unsetDefault(int $id): bool
    {
        $this->calls[] = "unsetDefault:{$id}";
        $row = $this->rows[$id] ?? null;
        if ($row === null || ! $row->isDefault()) {
            return false;
        }

        $this->rows[$id] = $this->copy($row, $id, false, $row->isActive());

        return true;
    }

    public function deactivate(int $id): bool
    {
        $this->calls[] = "deactivate:{$id}";
        $row = $this->rows[$id] ?? null;
        if ($row === null || ! $row->isActive()) {
            return false;
        }

        $this->rows[$id] = $this->copy($row, $id, false, false);

        return true;
    }

    public function deactivateMany(array $ids, ?array $partnerIds): int
    {
        $this->calls[] = 'deactivateMany:' . implode(',', $ids);
        $changed = 0;
        foreach ($ids as $id) {
            $row = $this->rows[$id] ?? null;
            if ($row !== null && $row->isActive() && ($partnerIds === null || in_array($row->partnerId, $partnerIds, true))) {
                $this->rows[$id] = $this->copy($row, $id, false, false);
                $changed++;
            }
        }

        return $changed;
    }

    public function delete(int $id): bool
    {
        $this->calls[] = "delete:{$id}";
        if (! isset($this->rows[$id])) {
            return false;
        }

        unset($this->rows[$id]);

        return true;
    }

    /**
     * Уникальный индекс тарифа по умолчанию: проверка без записи в журнал.
     */
    private function getDefaultByPartnerIdSilently(int $partnerId): ?Tariff
    {
        foreach ($this->rows as $row) {
            if ($row->partnerId === $partnerId && $row->isDefault()) {
                return $row;
            }
        }

        return null;
    }

    private function copy(Tariff $tariff, int $id, bool $isDefault, bool $isActive): Tariff
    {
        return new Tariff(
            id: $id,
            partnerId: $tariff->partnerId,
            name: $tariff->name,
            currency: $tariff->currency,
            graceMinutes: $tariff->graceMinutes,
            price: $tariff->price,
            isDefault: $isDefault,
            isActive: $isActive,
        );
    }
}
