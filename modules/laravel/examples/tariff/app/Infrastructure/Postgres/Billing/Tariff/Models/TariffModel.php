<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Billing\Tariff\Models;

use App\Common\Enums\CurrencyEnum;
use Carbon\CarbonImmutable;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\SoftDeletes;

/**
 * Строка billing.tariffs; у партнёра не больше одной строки с is_default (частичный уникальный индекс). Мягкое удаление:
 * удалённая строка (deleted_at) из запросов модели исключена.
 *
 * @property int $id
 * @property int $partner_id
 * @property string $name
 * @property CurrencyEnum $currency
 * @property int $grace_minutes доп. время на выезд после оплаты, минуты; 0 — отключено
 * @property int $price цена часа в минимальных единицах валюты
 * @property bool $is_default
 * @property bool $is_active
 * @property CarbonImmutable $created_at
 * @property ?CarbonImmutable $updated_at null — не обновлялся
 * @property ?CarbonImmutable $deleted_at null — не удалён
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TariffModel extends Model
{
    use SoftDeletes;

    protected $table = 'billing.tariffs';

    protected $fillable = [
        'partner_id',
        'name',
        'currency',
        'grace_minutes',
        'price',
    ];

    protected $casts = [
        'currency' => CurrencyEnum::class,
        'grace_minutes' => 'integer',
        'price' => 'integer',
        'is_default' => 'boolean',
        'is_active' => 'boolean',
        'created_at' => 'immutable_datetime',
        'updated_at' => 'immutable_datetime',
        'deleted_at' => 'immutable_datetime',
    ];
}
