<?php

declare(strict_types=1);

namespace App\Domains\Identity\Admin\Repositories;

use App\Domains\Identity\Admin\DTO\TokenClaimsDto;
use App\Domains\Identity\Admin\Exceptions\InvalidTokenException;
use SensitiveParameter;

/**
 * Проверка подписи и стандартных claims JWT в памяти, без обращения к сервису авторизации.
 *
 * @author Имя Фамилия <name@example.com>
 */
interface TokenVerifierInterface
{
    /**
     * @throws InvalidTokenException
     */
    public function verify(#[SensitiveParameter] string $token): TokenClaimsDto;
}
