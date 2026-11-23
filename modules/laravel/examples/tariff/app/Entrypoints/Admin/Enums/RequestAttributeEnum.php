<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Enums;

/**
 * Атрибуты запроса (`$request->attributes`), которые кладут middleware админки.
 *
 * @author Имя Фамилия <name@example.com>
 */
enum RequestAttributeEnum: string
{
    /** ?list<int>: партнёры администратора, null — без ограничения */
    case PARTNER_IDS = 'admin.partner_ids';
}
