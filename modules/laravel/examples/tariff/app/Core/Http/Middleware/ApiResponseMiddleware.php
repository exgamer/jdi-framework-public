<?php

declare(strict_types=1);

namespace App\Core\Http\Middleware;

use App\Core\Http\Responses\PaginatedResponse;
use Closure;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

/**
 * Обёртка успешного ответа API (алиас api.response): запись — `{"data": {...}}`, страница — `{"data": [...], "meta": {...}}`.
 * Ошибки приходят уже в формате `{"error": {...}}` из обработчика исключений и не трогаются; 204 — без тела, не оборачивается.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class ApiResponseMiddleware
{
    /**
     * @param Closure(Request): Response $next
     */
    public function handle(Request $request, Closure $next): Response
    {
        $response = $next($request);

        if (! $response instanceof JsonResponse || ! $response->isSuccessful()) {
            return $response;
        }

        // 204 — без тела: `response()->json(null, 204)` иначе отдаёт `{}`
        if ($response->isEmpty()) {
            return $response->setContent('');
        }

        $content = $response->getOriginalContent();
        if ($content instanceof PaginatedResponse) {
            return $response->setData(['data' => $content, 'meta' => $content->meta()]);
        }

        return $response->setData(['data' => $content]);
    }
}
