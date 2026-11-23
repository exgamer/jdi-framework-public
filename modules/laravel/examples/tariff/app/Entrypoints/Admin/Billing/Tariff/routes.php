<?php

declare(strict_types=1);

use App\Entrypoints\Admin\Billing\Tariff\Http\Controllers\TariffController;
use App\Entrypoints\Admin\Enums\AdminPermissionEnum;
use Illuminate\Support\Facades\Route;

// Право — на каждом маршруте: чтение и запись разделены по ролям.
// {id} без ограничения маршрута (whereNumber и т. п.): любой сегмент доходит до Request — неверный id 422, а не 404.
Route::middleware([
    'api.response',
    'auth:admin',
    'resolve.admin.partners',
])
    ->prefix('admin/v1')
    ->as('admin.')
    ->group(function () {
        Route::get('tariffs', [TariffController::class, 'index'])
            ->middleware('can:' . AdminPermissionEnum::TARIFFS_VIEW->value)
            ->name('tariffs.index');
        Route::get('tariffs/{id}', [TariffController::class, 'view'])
            ->middleware('can:' . AdminPermissionEnum::TARIFFS_VIEW->value)
            ->name('tariffs.view');
        Route::post('tariffs', [TariffController::class, 'create'])
            ->middleware(['can:' . AdminPermissionEnum::TARIFFS_CREATE->value, 'json.body'])
            ->name('tariffs.create');
        Route::patch('tariffs/{id}', [TariffController::class, 'update'])
            ->middleware(['can:' . AdminPermissionEnum::TARIFFS_UPDATE->value, 'json.body'])
            ->name('tariffs.update');
        Route::delete('tariffs/{id}', [TariffController::class, 'delete'])
            ->middleware('can:' . AdminPermissionEnum::TARIFFS_DELETE->value)
            ->name('tariffs.delete');
        Route::post('tariffs/deactivate', [TariffController::class, 'deactivateMany'])
            ->middleware(['can:' . AdminPermissionEnum::TARIFFS_UPDATE->value, 'json.body'])
            ->name('tariffs.deactivate-many');
        Route::post('tariffs/{id}/set-default', [TariffController::class, 'setDefault'])
            ->middleware('can:' . AdminPermissionEnum::TARIFFS_UPDATE->value)
            ->name('tariffs.set-default');
        Route::post('tariffs/{id}/deactivate', [TariffController::class, 'deactivate'])
            ->middleware('can:' . AdminPermissionEnum::TARIFFS_UPDATE->value)
            ->name('tariffs.deactivate');
    });
