<?php

declare(strict_types=1);

use App\Entrypoints\Admin\Billing\VatRate\Http\Controllers\VatRateController;
use App\Entrypoints\Admin\Enums\AdminPermissionEnum;
use Illuminate\Support\Facades\Route;

// Справочник без владельца: скоупа партнёров нет, право — на каждом маршруте
Route::middleware([
    'api.response',
    'auth:admin',
])
    ->prefix('admin/v1')
    ->as('admin.')
    ->group(function () {
        Route::get('vat-rates/{id}', [VatRateController::class, 'view'])
            ->middleware('can:' . AdminPermissionEnum::VAT_RATES_VIEW->value)
            ->name('vat-rates.view');
        Route::post('vat-rates', [VatRateController::class, 'create'])
            ->middleware(['can:' . AdminPermissionEnum::VAT_RATES_CREATE->value, 'json.body'])
            ->name('vat-rates.create');
    });
