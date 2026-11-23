<?php

declare(strict_types=1);

namespace Tests\Unit\Domains\Identity\Admin;

use App\Domains\Identity\Admin\DTO\TokenClaimsDto;
use App\Domains\Identity\Admin\Entities\Admin;
use App\Domains\Identity\Admin\Exceptions\InvalidTokenException;
use App\Domains\Identity\Admin\Exceptions\UnauthorizedException;
use App\Domains\Identity\Admin\Repositories\TokenVerifierInterface;
use App\Domains\Identity\Admin\Services\AdminAuthService;
use DateTimeImmutable;
use PHPUnit\Framework\TestCase;
use Tests\Fakes\InMemoryAdminRepository;
use Tests\Support\Fixtures;

/**
 * Аутентификация: токен, guard, актуальная запись администратора; права и партнёры — из хранилища.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class AdminAuthServiceTest extends TestCase
{
    private const GUARD = 'admin-api';

    public function test_loads_permissions_and_partners(): void
    {
        $repository = new InMemoryAdminRepository();
        $repository->add(Fixtures::admin(7, ['parking.admin.tariffs.view'], [3]));

        $admin = $this->service(new TokenClaimsDto(7, self::GUARD), $repository)->authenticate('token');

        self::assertTrue($admin->hasPermission('parking.admin.tariffs.view'));
        self::assertFalse($admin->hasPermission('parking.admin.tariffs.update'));
        self::assertSame([3], $admin->partnerIds);
    }

    public function test_rejects_other_guard_unknown_and_revoked_admin(): void
    {
        $repository = new InMemoryAdminRepository();
        $repository->add(Fixtures::admin(1, [], []));
        $repository->add(new Admin(2, [], new DateTimeImmutable(), [], []));

        foreach ([new TokenClaimsDto(1, 'api'), new TokenClaimsDto(99, self::GUARD), new TokenClaimsDto(2, self::GUARD)] as $claims) {
            try {
                $this->service($claims, $repository)->authenticate('token');
                self::fail("admin {$claims->adminId} ({$claims->guardName}) must be rejected");
            } catch (UnauthorizedException) {
                self::addToAssertionCount(1);
            }
        }
    }

    public function test_invalid_token_does_not_touch_storage(): void
    {
        $repository = new InMemoryAdminRepository();
        $verifier = new class () implements TokenVerifierInterface {
            public function verify(string $token): TokenClaimsDto
            {
                throw new InvalidTokenException('bad signature');
            }
        };

        try {
            (new AdminAuthService($verifier, $repository, self::GUARD))->authenticate('token');
            self::fail('invalid token must be rejected');
        } catch (InvalidTokenException) {
            self::assertSame([], $repository->calls);
        }
    }

    public function test_super_admin_has_any_permission(): void
    {
        self::assertTrue(Fixtures::superAdmin(1)->hasPermission('parking.admin.tariffs.update'));
    }

    private function service(TokenClaimsDto $claims, InMemoryAdminRepository $repository): AdminAuthService
    {
        $verifier = new class ($claims) implements TokenVerifierInterface {
            public function __construct(private readonly TokenClaimsDto $claims)
            {
            }

            public function verify(string $token): TokenClaimsDto
            {
                return $this->claims;
            }
        };

        return new AdminAuthService($verifier, $repository, self::GUARD);
    }
}
