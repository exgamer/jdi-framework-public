<?php

declare(strict_types=1);

namespace App\Domains\Identity\Admin\Services;

use App\Domains\Identity\Admin\Entities\Admin;
use App\Domains\Identity\Admin\Exceptions\InvalidTokenException;
use App\Domains\Identity\Admin\Exceptions\UnauthorizedException;
use App\Domains\Identity\Admin\Repositories\AdminRepositoryInterface;
use App\Domains\Identity\Admin\Repositories\TokenVerifierInterface;
use SensitiveParameter;

/**
 * Аутентификация по JWT: подпись и claims — в памяти, затем актуальная запись администратора, его права и партнёры из БД.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class AdminAuthService implements AdminAuthServiceInterface
{
    /**
     * @param string $guardName принимаемый guard токена (admin-api)
     */
    public function __construct(
        private readonly TokenVerifierInterface $verifier,
        private readonly AdminRepositoryInterface $repository,
        private readonly string $guardName,
    ) {
    }

    /**
     * @throws InvalidTokenException
     * @throws UnauthorizedException
     */
    public function authenticate(#[SensitiveParameter] string $token): Admin
    {
        $claims = $this->verifier->verify($token);
        if ($claims->guardName !== $this->guardName) {
            throw new UnauthorizedException("guard {$claims->guardName} is not accepted");
        }

        $admin = $this->repository->getById($claims->adminId);
        if ($admin === null || $admin->revokedAt !== null) {
            throw new UnauthorizedException("admin not found or revoked (admin_id={$claims->adminId})");
        }

        $permissions = $this->repository->getPermissionNames($admin->id);
        $partnerIds = $this->repository->getPartnerIds($admin->id);

        return $admin->withAccess($permissions, $partnerIds);
    }
}
