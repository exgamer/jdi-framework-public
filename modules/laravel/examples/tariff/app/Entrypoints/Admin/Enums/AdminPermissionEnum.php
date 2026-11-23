<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Enums;

/**
 * Права админки на маршрутах (`can:` — Gate с тем же именем); чтение и запись тарифов разделены по ролям.
 *
 * @author Имя Фамилия <name@example.com>
 */
enum AdminPermissionEnum: string
{
    case TARIFFS_VIEW = 'parking.admin.tariffs.view';
    case TARIFFS_CREATE = 'parking.admin.tariffs.create';
    case TARIFFS_UPDATE = 'parking.admin.tariffs.update';
    case TARIFFS_DELETE = 'parking.admin.tariffs.delete';
    case VAT_RATES_VIEW = 'parking.admin.vat-rates.view';
    case VAT_RATES_CREATE = 'parking.admin.vat-rates.create';
}
