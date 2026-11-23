<?php

declare(strict_types=1);

namespace App\Core\Http\Middleware;

use Closure;
use Illuminate\Http\Request;
use JsonException;
use Symfony\Component\HttpFoundation\Response;
use Symfony\Component\HttpKernel\Exception\BadRequestHttpException;
use Symfony\Component\HttpKernel\Exception\HttpException;
use Symfony\Component\HttpKernel\Exception\UnsupportedMediaTypeHttpException;

/**
 * Тело маршрута (алиас json.body) — только JSON-объект до 1 МБ: иной Content-Type — 415, больше предела — 413,
 * не разбирается или не объект — 400. Без этой проверки Laravel молча читает битое тело как пустое — и вместо 400 отдаёт 422.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class RequireJsonBody
{
    public const MAX_BYTES = 1_048_576;

    /**
     * @param Closure(Request): Response $next
     *
     * @throws HttpException
     */
    public function handle(Request $request, Closure $next): Response
    {
        if (! $request->isJson()) {
            throw new UnsupportedMediaTypeHttpException();
        }

        $body = $request->getContent();
        if (strlen($body) > self::MAX_BYTES) {
            throw new HttpException(Response::HTTP_REQUEST_ENTITY_TOO_LARGE);
        }

        try {
            $decoded = json_decode($body, false, 512, JSON_THROW_ON_ERROR);
        } catch (JsonException $e) {
            throw new BadRequestHttpException(previous: $e);
        }

        if (! is_object($decoded)) {
            throw new BadRequestHttpException();
        }

        return $next($request);
    }
}
