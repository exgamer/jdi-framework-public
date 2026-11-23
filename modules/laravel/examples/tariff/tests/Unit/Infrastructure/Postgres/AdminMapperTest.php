<?php

declare(strict_types=1);

namespace Tests\Unit\Infrastructure\Postgres;

use App\Domains\Identity\Admin\Enums\AdminSystemRoleEnum;
use App\Infrastructure\Postgres\Identity\Admin\Mappers\AdminMapper;
use App\Infrastructure\Postgres\Identity\Admin\Models\AdminModel;
use PHPUnit\Framework\TestCase;

/**
 * Роли из jsonb: неизвестные и не строки прав не дают.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class AdminMapperTest extends TestCase
{
    public function test_unknown_roles_are_dropped(): void
    {
        $model = new AdminModel();
        $model->setRawAttributes(['id' => 5, 'system_roles' => '["super-admin", "auditor", 1]', 'revoked_at' => null]);

        $admin = AdminMapper::toEntity($model);

        self::assertSame(5, $admin->id);
        self::assertSame([AdminSystemRoleEnum::SUPER_ADMIN], $admin->systemRoles);
        self::assertNull($admin->revokedAt);
    }
}
