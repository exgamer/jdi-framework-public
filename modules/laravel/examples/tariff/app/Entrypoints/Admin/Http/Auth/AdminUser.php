<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Http\Auth;

use App\Domains\Identity\Admin\Entities\Admin;
use Illuminate\Contracts\Auth\Authenticatable;
use LogicException;

/**
 * Аутентифицированный администратор для guard admin: `$request->user()` и Gate; пароля и «запомнить меня» у JWT нет.
 *
 * @author Имя Фамилия <name@example.com>
 */
final readonly class AdminUser implements Authenticatable
{
    /** Guard админки (config/auth.php, auth:admin на маршрутах) */
    public const GUARD = 'admin';

    public function __construct(
        public Admin $admin,
    ) {
    }

    public function getAuthIdentifierName(): string
    {
        return 'id';
    }

    public function getAuthIdentifier(): int
    {
        return $this->admin->id;
    }

    public function getAuthPasswordName(): string
    {
        return 'password';
    }

    /**
     * @throws LogicException
     */
    public function getAuthPassword(): string
    {
        throw new LogicException('admin is authenticated by JWT, there is no password');
    }

    public function getRememberToken(): string
    {
        return '';
    }

    public function setRememberToken($value): void
    {
    }

    public function getRememberTokenName(): string
    {
        return '';
    }
}
