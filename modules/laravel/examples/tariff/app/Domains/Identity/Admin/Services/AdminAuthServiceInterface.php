<?php

declare(strict_types=1);

namespace App\Domains\Identity\Admin\Services;

use App\Domains\Identity\Admin\Entities\Admin;
use App\Domains\Identity\Admin\Exceptions\InvalidTokenException;
use App\Domains\Identity\Admin\Exceptions\UnauthorizedException;
use SensitiveParameter;

/**
 * Аутентификация администратора по JWT сервиса авторизации.
 *
 * @author Имя Фамилия <name@example.com>
 */
interface AdminAuthServiceInterface
{
    /**
     * Актуальный администратор с правами и партнёрами; сбой хранилища пробрасывается как есть (500).
     *
     * @throws InvalidTokenException
     * @throws UnauthorizedException
     */
    public function authenticate(#[SensitiveParameter] string $token): Admin;
}
