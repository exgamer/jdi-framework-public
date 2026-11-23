<?php

declare(strict_types=1);

namespace App\Core\Http\Middleware;

use Closure;
use Illuminate\Http\Request;
use Psr\Log\LoggerInterface;
use Symfony\Component\HttpFoundation\Response;

/**
 * Строка лога на каждый запрос: метод, шаблон маршрута (не путь с id — кардинальность), статус, длительность.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class LogRequest
{
    public function __construct(
        private readonly LoggerInterface $logger,
    ) {
    }

    /**
     * @param Closure(Request): Response $next
     */
    public function handle(Request $request, Closure $next): Response
    {
        $startedAt = hrtime(true);
        $response = $next($request);

        $route = $request->route();
        $this->logger->info('http request', [
            'method' => $request->getMethod(),
            'route' => $route === null ? null : '/' . ltrim($route->uri(), '/'),
            'status' => $response->getStatusCode(),
            'duration_ms' => intdiv(hrtime(true) - $startedAt, 1_000_000),
        ]);

        return $response;
    }
}
