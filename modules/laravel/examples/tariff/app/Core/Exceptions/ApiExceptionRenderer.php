<?php

declare(strict_types=1);

namespace App\Core\Exceptions;

use App\Core\Http\Client\ExternalServiceErrorException;
use App\Core\Http\Client\ExternalServiceTimeoutException;
use App\Core\Http\Client\ExternalServiceUnavailableException;
use App\Core\Http\HeaderEnum;
use Illuminate\Auth\AuthenticationException;
use Illuminate\Http\JsonResponse;
use Illuminate\Validation\ValidationException as LaravelValidationException;
use Symfony\Component\HttpFoundation\Response;
use Symfony\Component\HttpKernel\Exception\HttpExceptionInterface;
use Throwable;

/**
 * Любая ошибка — ответ формата API `{"error": {"code", "message", "fields"}}` (fields — только у 422 по полям); код — по
 * семантике HTTP. Тексты фреймворка, пути и причины 500 клиенту не отдаются; отчёт в трекер — отдельно, обработчиком Laravel.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class ApiExceptionRenderer
{
    /** Сообщение клиенту по статусу для ошибок фреймворка и маршрутизатора */
    private const MESSAGES = [
        Response::HTTP_BAD_REQUEST => 'тело запроса — один JSON-объект',
        Response::HTTP_UNAUTHORIZED => 'требуется авторизация',
        Response::HTTP_FORBIDDEN => 'недостаточно прав',
        Response::HTTP_NOT_FOUND => 'не найдено',
        Response::HTTP_METHOD_NOT_ALLOWED => 'метод не поддерживается',
        Response::HTTP_REQUEST_ENTITY_TOO_LARGE => 'тело запроса больше 1 МБ',
        Response::HTTP_UNSUPPORTED_MEDIA_TYPE => 'тело запроса — только application/json',
        Response::HTTP_UNPROCESSABLE_ENTITY => 'данные не прошли проверку',
        Response::HTTP_TOO_MANY_REQUESTS => 'слишком много запросов',
        Response::HTTP_INTERNAL_SERVER_ERROR => 'внутренняя ошибка сервера',
        Response::HTTP_BAD_GATEWAY => 'внешний сервис ответил ошибкой, повторите запрос позже',
        Response::HTTP_SERVICE_UNAVAILABLE => 'сервис недоступен, повторите запрос позже',
        Response::HTTP_GATEWAY_TIMEOUT => 'внешний сервис не ответил вовремя, повторите запрос позже',
    ];

    private const CODES = [
        Response::HTTP_BAD_REQUEST => 'bad_request',
        Response::HTTP_UNAUTHORIZED => 'unauthorized',
        Response::HTTP_FORBIDDEN => 'forbidden',
        Response::HTTP_NOT_FOUND => 'not_found',
        Response::HTTP_METHOD_NOT_ALLOWED => 'method_not_allowed',
        Response::HTTP_REQUEST_ENTITY_TOO_LARGE => 'payload_too_large',
        Response::HTTP_UNSUPPORTED_MEDIA_TYPE => 'unsupported_media_type',
        Response::HTTP_UNPROCESSABLE_ENTITY => 'validation_failed',
        Response::HTTP_TOO_MANY_REQUESTS => 'too_many_requests',
        Response::HTTP_BAD_GATEWAY => 'bad_gateway',
        Response::HTTP_SERVICE_UNAVAILABLE => 'service_unavailable',
        Response::HTTP_GATEWAY_TIMEOUT => 'gateway_timeout',
    ];

    public function render(Throwable $e): JsonResponse
    {
        return match (true) {
            $e instanceof ValidationException => $this->error(Response::HTTP_UNPROCESSABLE_ENTITY, self::MESSAGES[Response::HTTP_UNPROCESSABLE_ENTITY], $e->fields),
            $e instanceof LaravelValidationException => $this->error(Response::HTTP_UNPROCESSABLE_ENTITY, self::MESSAGES[Response::HTTP_UNPROCESSABLE_ENTITY], $this->firstMessages($e)),
            $e instanceof NotFoundException => $this->error(Response::HTTP_NOT_FOUND, $e->getMessage()),
            $e instanceof UnprocessableException => $this->error(Response::HTTP_UNPROCESSABLE_ENTITY, $e->getMessage()),
            $e instanceof AuthenticationException => $this->byStatus(Response::HTTP_UNAUTHORIZED),
            $e instanceof ExternalServiceErrorException => $this->byStatus(Response::HTTP_BAD_GATEWAY),
            $e instanceof ExternalServiceUnavailableException => $this->byStatus(Response::HTTP_SERVICE_UNAVAILABLE),
            $e instanceof ExternalServiceTimeoutException => $this->byStatus(Response::HTTP_GATEWAY_TIMEOUT),
            $e instanceof HttpExceptionInterface => $this->httpException($e),
            default => $this->byStatus(Response::HTTP_INTERNAL_SERVER_ERROR),
        };
    }

    /**
     * Ошибка маршрутизатора и middleware фреймворка: статус и заголовки (`Allow` у 405) — его, текст — свой.
     */
    private function httpException(HttpExceptionInterface $e): JsonResponse
    {
        $response = $this->byStatus($e->getStatusCode());
        $allow = $e->getHeaders()[HeaderEnum::ALLOW->value] ?? null;
        if (is_string($allow)) {
            $response->headers->set(HeaderEnum::ALLOW->value, $allow);
        }

        return $response;
    }

    private function byStatus(int $status): JsonResponse
    {
        if (! array_key_exists($status, self::MESSAGES)) {
            $status = Response::HTTP_INTERNAL_SERVER_ERROR;
        }

        return $this->error($status, self::MESSAGES[$status]);
    }

    /**
     * @param array<string, string> $fields
     */
    private function error(int $status, string $message, array $fields = []): JsonResponse
    {
        $error = ['code' => self::CODES[$status] ?? 'internal_error', 'message' => $message];
        if ($fields !== []) {
            $error['fields'] = $fields;
        }

        return new JsonResponse(['error' => $error], $status);
    }

    /**
     * @return array<string, string> поле => первое сообщение
     */
    private function firstMessages(LaravelValidationException $e): array
    {
        $fields = [];
        foreach ($e->errors() as $field => $messages) {
            $first = $messages[0] ?? null;
            if (is_string($first)) {
                $fields[$field] = $first;
            }
        }

        return $fields;
    }
}
