<?php

declare(strict_types=1);

use App\Core\Exceptions\ApiExceptionRenderer;
use App\Core\Exceptions\AppException;
use App\Core\Http\Middleware\ApiResponseMiddleware;
use App\Core\Http\Middleware\AssignRequestId;
use App\Core\Http\Middleware\LogRequest;
use App\Core\Http\Middleware\RequireJsonBody;
use App\Core\Http\Middleware\ResponseHeaders;
use App\Entrypoints\Admin\Http\Middleware\ResolveAdminPartners;
use Illuminate\Foundation\Application;
use Illuminate\Foundation\Configuration\Exceptions;
use Illuminate\Foundation\Configuration\Middleware;
use Illuminate\Http\Middleware\HandleCors;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Route;

return Application::configure(basePath: dirname(__DIR__))
    ->withRouting(
        using: static function (): void {
            Route::group([], __DIR__ . '/../app/Entrypoints/System/Health/routes.php');
            Route::group([], __DIR__ . '/../app/Entrypoints/Admin/Billing/Tariff/routes.php');
            Route::group([], __DIR__ . '/../app/Entrypoints/Admin/Billing/VatRate/routes.php');
            if (config('api-docs.enabled') === true) {
                Route::group([], __DIR__ . '/../app/Entrypoints/System/ApiDocs/routes.php');
            }
        },
        commands: __DIR__ . '/../routes/console.php',
    )
    ->withMiddleware(static function (Middleware $middleware): void {
        // CORS не включён: админка ходит через тот же origin (шлюз)
        $middleware->remove(HandleCors::class);
        $middleware->prepend(AssignRequestId::class);
        $middleware->append([ResponseHeaders::class, LogRequest::class]);
        $middleware->alias([
            'api.response' => ApiResponseMiddleware::class,
            'json.body' => RequireJsonBody::class,
            'resolve.admin.partners' => ResolveAdminPartners::class,
        ]);
        // Гость — 401: страницы входа у API нет
        $middleware->redirectGuestsTo(static fn (): ?string => null);
    })
    ->withExceptions(static function (Exceptions $exceptions): void {
        $exceptions->dontReport([AppException::class]);
        $exceptions->shouldRenderJsonWhen(static fn (): bool => true);
        $exceptions->render(static fn (Throwable $e, Request $request) => (new ApiExceptionRenderer())->render($e));
    })
    ->create();
