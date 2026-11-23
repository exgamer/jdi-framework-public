<?php

declare(strict_types=1);

namespace App\Domains\Identity\Admin\DTO;

/**
 * Проверенные claims JWT сервиса авторизации.
 *
 * @author Имя Фамилия <name@example.com>
 */
final readonly class TokenClaimsDto
{
    /**
     * @param string $guardName guard, которым выпущен токен; принимается только настроенный
     */
    public function __construct(
        public int $adminId,
        public string $guardName,
    ) {
    }
}
