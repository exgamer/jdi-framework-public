<?php

declare(strict_types=1);

namespace App\Core\Http\Middleware;

use App\Core\Http\HeaderEnum;
use Closure;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

/**
 * Заголовки каждого ответа: `nosniff`; JSON — с кодировкой и без \u-экранирования кириллицы. Версию PHP (`X-Powered-By`)
 * убирает `expose_php = Off` образа, заголовок `Server` — Caddyfile.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class ResponseHeaders
{
    /**
     * @param Closure(Request): Response $next
     */
    public function handle(Request $request, Closure $next): Response
    {
        $response = $next($request);

        $response->headers->set(HeaderEnum::CONTENT_TYPE_OPTIONS->value, 'nosniff');
        // 204 — без тела и без типа: перекодирование вернуло бы `{}`
        if ($response instanceof JsonResponse && ! $response->isEmpty()) {
            $response->setEncodingOptions($response->getEncodingOptions() | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
            $response->headers->set(HeaderEnum::CONTENT_TYPE->value, 'application/json; charset=utf-8');
        }

        return $response;
    }
}
