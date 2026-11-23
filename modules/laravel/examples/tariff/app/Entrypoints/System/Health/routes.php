<?php

declare(strict_types=1);

use App\Entrypoints\System\Health\Http\Controllers\HealthController;
use Illuminate\Support\Facades\Route;

// Пробы оркестратора — без аутентификации: снаружи закрываются на ingress
Route::middleware(['api.response'])
    ->prefix('health')
    ->as('health.')
    ->group(function () {
        Route::get('live', [HealthController::class, 'live'])->name('live');
        Route::get('ready', [HealthController::class, 'ready'])->name('ready');
    });
