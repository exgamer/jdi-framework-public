<?php

declare(strict_types=1);

namespace App\Domains\Identity\Admin\Enums;

/**
 * Системные роли администратора.
 *
 * @author Имя Фамилия <name@example.com>
 */
enum AdminSystemRoleEnum: string
{
    /** Без ограничений по правам и партнёрам */
    case SUPER_ADMIN = 'super-admin';
}
