<?php

declare(strict_types=1);

namespace App\Domains\Identity\Admin\Repositories;

use App\Domains\Identity\Admin\Entities\Admin;

/**
 * Администраторы, их права и партнёры.
 *
 * @author Имя Фамилия <name@example.com>
 */
interface AdminRepositoryInterface
{
    /**
     * Администратор без прав и партнёров; не найден — null.
     */
    public function getById(int $id): ?Admin;

    /**
     * @return list<string>
     */
    public function getPermissionNames(int $adminId): array;

    /**
     * @return list<int>
     */
    public function getPartnerIds(int $adminId): array;
}
