<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Identity\Admin\Mappers;

use App\Domains\Identity\Admin\Entities\Admin;
use App\Domains\Identity\Admin\Enums\AdminSystemRoleEnum;
use App\Infrastructure\Postgres\Identity\Admin\Models\AdminModel;

/**
 * Строка identity.admins → администратор без прав и партнёров (их читают отдельными запросами).
 *
 * @author Имя Фамилия <name@example.com>
 */
final class AdminMapper
{
    public static function toEntity(AdminModel $model): Admin
    {
        return new Admin(
            id: $model->id,
            systemRoles: self::systemRoles($model->system_roles),
            revokedAt: $model->revoked_at,
            permissions: [],
            partnerIds: [],
        );
    }

    /**
     * Роли из jsonb: неизвестная роль и не строка пропускаются — прав они не дают.
     *
     * @param array<mixed> $raw
     *
     * @return list<AdminSystemRoleEnum>
     */
    private static function systemRoles(array $raw): array
    {
        $roles = [];
        foreach ($raw as $value) {
            $role = is_string($value) ? AdminSystemRoleEnum::tryFrom($value) : null;
            if ($role !== null) {
                $roles[] = $role;
            }
        }

        return $roles;
    }
}
