<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Identity\Admin\Models;

use Carbon\CarbonImmutable;
use Illuminate\Database\Eloquent\Model;

/**
 * Строка identity.admins; таблицу ведёт сервис авторизации, здесь — только чтение.
 *
 * @property int $id
 * @property array<mixed> $system_roles jsonb: список системных ролей
 * @property ?CarbonImmutable $revoked_at доступ отозван
 * @property CarbonImmutable $created_at
 *
 * @author Имя Фамилия <name@example.com>
 */
final class AdminModel extends Model
{
    public $timestamps = false;

    protected $table = 'identity.admins';

    protected $fillable = [];

    protected $casts = [
        'system_roles' => 'array',
        'revoked_at' => 'immutable_datetime',
        'created_at' => 'immutable_datetime',
    ];
}
