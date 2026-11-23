<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Billing\VatRate\Models;

use Carbon\CarbonImmutable;
use Illuminate\Database\Eloquent\Model;

/**
 * Строка billing.vat_rates.
 *
 * @property int $id
 * @property string $name
 * @property int $percent ставка в целых процентах
 * @property CarbonImmutable $created_at
 * @property ?CarbonImmutable $updated_at null — не обновлялась
 *
 * @author Имя Фамилия <name@example.com>
 */
final class VatRateModel extends Model
{
    protected $table = 'billing.vat_rates';

    protected $fillable = [
        'name',
        'percent',
    ];

    protected $casts = [
        'percent' => 'integer',
        'created_at' => 'immutable_datetime',
        'updated_at' => 'immutable_datetime',
    ];
}
