<?php

declare(strict_types=1);

use App\Entrypoints\System\ApiDocs\Http\Controllers\ApiDocsController;
use Illuminate\Support\Facades\Route;

// Подключается в bootstrap/app.php только при API_DOCS_ENABLED=true: на проде схемы нет
Route::get('api-docs/openapi.json', [ApiDocsController::class, 'show'])->name('api-docs');
