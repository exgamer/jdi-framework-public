<?php

declare(strict_types=1);

namespace Tests\Integration;

use App\Common\Enums\CurrencyEnum;
use App\Domains\Identity\Admin\Enums\AdminSystemRoleEnum;
use App\Infrastructure\Postgres\Identity\Admin\Repositories\AdminRepository;
use App\Infrastructure\Postgres\Identity\Partner\Repositories\PartnerRepository;
use Illuminate\Support\Facades\DB;

/**
 * Администраторы, права и партнёры из identity.*: jsonb ролей, отзыв доступа, списки по порядку.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class IdentityRepositoriesTest extends PostgresTestCase
{
    public function test_admin_with_roles_permissions_and_partners(): void
    {
        DB::table('identity.partners')->insert([['id' => 4, 'currency' => 'USD', 'is_active' => false], ['id' => 3, 'currency' => 'KZT', 'is_active' => true]]);
        DB::table('identity.admins')->insert(['id' => 7, 'system_roles' => '["super-admin"]', 'revoked_at' => '2026-10-01 00:00:00+00']);
        DB::table('identity.admin_permissions')->insert([['admin_id' => 7, 'permission' => 'parking.admin.tariffs.view'], ['admin_id' => 7, 'permission' => 'parking.admin.tariffs.create']]);
        DB::table('identity.admin_partners')->insert([['admin_id' => 7, 'partner_id' => 4], ['admin_id' => 7, 'partner_id' => 3]]);
        $repository = new AdminRepository();

        $admin = $repository->getById(7);

        self::assertSame([AdminSystemRoleEnum::SUPER_ADMIN], $admin?->systemRoles);
        self::assertNotNull($admin->revokedAt);
        self::assertSame(['parking.admin.tariffs.create', 'parking.admin.tariffs.view'], $repository->getPermissionNames(7));
        self::assertSame([3, 4], $repository->getPartnerIds(7));
        self::assertNull($repository->getById(8));
    }

    public function test_partner(): void
    {
        DB::table('identity.partners')->insert(['id' => 4, 'currency' => 'USD', 'is_active' => false]);
        $repository = new PartnerRepository();

        $partner = $repository->getById(4);

        self::assertSame(CurrencyEnum::USD, $partner?->currency);
        self::assertFalse($partner->isActive);
        self::assertNull($repository->getById(5));
    }
}
