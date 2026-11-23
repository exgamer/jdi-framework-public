<?php

declare(strict_types=1);

namespace Tests\Fakes;

use App\Domains\Identity\Admin\Entities\Admin;
use App\Domains\Identity\Admin\Repositories\AdminRepositoryInterface;

/**
 * Администраторы в памяти: запись — без прав и партнёров, права и партнёры — отдельно, как в identity.*.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class InMemoryAdminRepository implements AdminRepositoryInterface
{
    /** @var array<int, Admin> */
    private array $admins = [];

    /** @var list<string> */
    public array $calls = [];

    public function add(Admin $admin): void
    {
        $this->admins[$admin->id] = $admin;
    }

    public function getById(int $id): ?Admin
    {
        $this->calls[] = "getById:{$id}";
        $admin = $this->admins[$id] ?? null;

        return $admin?->withAccess([], []);
    }

    public function getPermissionNames(int $adminId): array
    {
        $this->calls[] = "getPermissionNames:{$adminId}";

        return $this->admins[$adminId]->permissions ?? [];
    }

    public function getPartnerIds(int $adminId): array
    {
        $this->calls[] = "getPartnerIds:{$adminId}";

        return $this->admins[$adminId]->partnerIds ?? [];
    }
}
