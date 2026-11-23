<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Identity\Admin\Models;

use Illuminate\Database\Eloquent\Model;

/**
 * Строка identity.admin_partners: партнёр, доступный администратору; ключ — (admin_id, partner_id), только чтение.
 *
 * @property int $admin_id
 * @property int $partner_id
 *
 * @author Имя Фамилия <name@example.com>
 */
final class AdminPartnerModel extends Model
{
    public $timestamps = false;

    protected $table = 'identity.admin_partners';

    protected $fillable = [];

    protected $casts = [
        'partner_id' => 'integer',
    ];
}
