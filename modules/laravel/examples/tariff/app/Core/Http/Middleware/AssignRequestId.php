<?php

declare(strict_types=1);

namespace App\Core\Http\Middleware;

use App\Core\Http\HeaderEnum;
use App\Core\Logging\ContextKeyEnum;
use Closure;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Context;
use Illuminate\Support\Str;
use Symfony\Component\HttpFoundation\Response;

/**
 * Сквозной id запроса: `X-Request-ID` клиента или новый UUID — в контекст (каждая запись лога, исходящие запросы) и в ответ.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class AssignRequestId
{
    /** Принимается только безопасный id: он попадает в логи и заголовки других сервисов */
    private const ACCEPTED = '/^[A-Za-z0-9._-]{1,128}$/';

    /**
     * @param Closure(Request): Response $next
     */
    public function handle(Request $request, Closure $next): Response
    {
        $incoming = $request->headers->get(HeaderEnum::REQUEST_ID->value);
        $requestId = is_string($incoming) && preg_match(self::ACCEPTED, $incoming) === 1 ? $incoming : (string) Str::uuid();

        Context::add(ContextKeyEnum::REQUEST_ID->value, $requestId);

        $response = $next($request);
        $response->headers->set(HeaderEnum::REQUEST_ID->value, $requestId);

        return $response;
    }
}
