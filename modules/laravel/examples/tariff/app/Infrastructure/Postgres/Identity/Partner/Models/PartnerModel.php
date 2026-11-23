<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Identity\Partner\Models;

use App\Common\Enums\CurrencyEnum;
use Carbon\CarbonImmutable;
use Illuminate\Database\Eloquent\Model;

/**
 * Строка identity.partners; таблицу ведёт сервис партнёров, здесь — только чтение.
 *
 * @property int $id
 * @property bool $is_active
 * @property CurrencyEnum $currency валюта расчётов партнёра
 * @property CarbonImmutable $created_at
 *
 * @author Имя Фамилия <name@example.com>
 */
final class PartnerModel extends Model
{
    public $timestamps = false;

    protected $table = 'identity.partners';

    protected $fillable = [];

    protected $casts = [
        'is_active' => 'boolean',
        'currency' => CurrencyEnum::class,
        'created_at' => 'immutable_datetime',
    ];
}
