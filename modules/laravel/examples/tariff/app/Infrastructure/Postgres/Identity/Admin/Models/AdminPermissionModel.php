<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Identity\Admin\Models;

use Illuminate\Database\Eloquent\Model;

/**
 * Строка identity.admin_permissions: право администратора; ключ — (admin_id, permission), только чтение.
 *
 * @property int $admin_id
 * @property string $permission имя права (parking.admin.tariffs.view)
 *
 * @author Имя Фамилия <name@example.com>
 */
final class AdminPermissionModel extends Model
{
    public $timestamps = false;

    protected $table = 'identity.admin_permissions';

    protected $fillable = [];
}
