<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Identity\Admin\Repositories;

use App\Domains\Identity\Admin\Entities\Admin;
use App\Domains\Identity\Admin\Repositories\AdminRepositoryInterface;
use App\Infrastructure\Postgres\Identity\Admin\Mappers\AdminMapper;
use App\Infrastructure\Postgres\Identity\Admin\Models\AdminModel;
use App\Infrastructure\Postgres\Identity\Admin\Models\AdminPartnerModel;
use App\Infrastructure\Postgres\Identity\Admin\Models\AdminPermissionModel;

/**
 * Администраторы, их права и партнёры в identity.*.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class AdminRepository implements AdminRepositoryInterface
{
    public function getById(int $id): ?Admin
    {
        $model = AdminModel::query()->whereKey($id)->first();

        return $model === null ? null : AdminMapper::toEntity($model);
    }

    public function getPermissionNames(int $adminId): array
    {
        /** @var list<string> */
        return AdminPermissionModel::query()
            ->where('admin_id', $adminId)
            ->orderBy('permission')
            ->pluck('permission')
            ->all();
    }

    public function getPartnerIds(int $adminId): array
    {
        /** @var list<int> */
        return AdminPartnerModel::query()
            ->where('admin_id', $adminId)
            ->orderBy('partner_id')
            ->pluck('partner_id')
            ->all();
    }
}
