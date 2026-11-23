<?php

declare(strict_types=1);

namespace Tests\Fakes;

use App\Domains\Billing\VatRate\Entities\VatRate;
use App\Domains\Billing\VatRate\Repositories\VatRateRepositoryInterface;

/**
 * Ставки НДС в памяти с той же семантикой, что у Postgres-репозитория. `$calls` — журнал вызовов.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class InMemoryVatRateRepository implements VatRateRepositoryInterface
{
    /** @var array<int, VatRate> */
    private array $rows = [];

    /** @var list<string> */
    public array $calls = [];

    private int $nextId = 1;

    public function add(VatRate $vatRate): VatRate
    {
        $id = $vatRate->id ?? $this->nextId;
        $this->nextId = max($this->nextId, $id + 1);
        $this->rows[$id] = new VatRate(id: $id, name: $vatRate->name, percent: $vatRate->percent);

        return $this->rows[$id];
    }

    public function getById(int $id): ?VatRate
    {
        $this->calls[] = "getById:{$id}";

        return $this->rows[$id] ?? null;
    }

    public function create(VatRate $vatRate): VatRate
    {
        $this->calls[] = 'create';

        return $this->add($vatRate);
    }
}
