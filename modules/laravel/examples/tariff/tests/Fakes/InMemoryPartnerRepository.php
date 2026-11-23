<?php

declare(strict_types=1);

namespace Tests\Fakes;

use App\Domains\Identity\Partner\Entities\Partner;
use App\Domains\Identity\Partner\Repositories\PartnerRepositoryInterface;

/**
 * Партнёры в памяти.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class InMemoryPartnerRepository implements PartnerRepositoryInterface
{
    /** @var array<int, Partner> */
    private array $partners = [];

    /** @var list<string> */
    public array $calls = [];

    public function add(Partner $partner): void
    {
        $this->partners[$partner->id] = $partner;
    }

    public function getById(int $id): ?Partner
    {
        $this->calls[] = "getById:{$id}";

        return $this->partners[$id] ?? null;
    }
}
