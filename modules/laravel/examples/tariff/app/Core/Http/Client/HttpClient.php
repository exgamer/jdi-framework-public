<?php

declare(strict_types=1);

namespace App\Core\Http\Client;

use App\Core\Http\HeaderEnum;
use App\Core\Logging\ContextKeyEnum;
use GuzzleHttp\Exception\ConnectTimeoutException;
use GuzzleHttp\Exception\NetworkTimeoutException;
use GuzzleHttp\Exception\ResponseTimeoutException;
use Illuminate\Http\Client\ConnectionException;
use Illuminate\Http\Client\Factory;
use Illuminate\Http\Client\PendingRequest;
use Illuminate\Http\Client\RequestException;
use Illuminate\Support\Facades\Context;
use Symfony\Component\HttpFoundation\Request;
use Throwable;

/**
 * HTTP-клиент внешнего сервиса поверх `Http` Laravel: базовый URL, таймаут попытки, `X-Request-ID`, повтор GET на
 * временной ошибке, предел ответа, типизированные ошибки. Адаптер сервиса задаёт только путь и разбор DTO.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class HttpClient
{
    private const MAX_ATTEMPTS = 3;

    private const BASE_PAUSE_MS = 100;

    private const MAX_RESPONSE_BYTES = 1_048_576;

    private const TEMPORARY_STATUSES = [502, 503, 504];

    public function __construct(
        private readonly Factory $http,
        private readonly HttpClientSettings $settings,
    ) {
    }

    /**
     * GET с JSON-объектом в ответе.
     *
     * @return array<mixed>
     *
     * @throws ExternalServiceErrorException ответ не 2xx (статус в исключении), не JSON-объект или больше предела
     * @throws ExternalServiceUnavailableException
     * @throws ExternalServiceTimeoutException
     */
    public function getJson(string $path): array
    {
        try {
            $response = $this->request()->get($path);
        } catch (ConnectionException $e) {
            throw $this->connectionFailure($e);
        }

        if (! $response->successful()) {
            throw new ExternalServiceErrorException($this->settings->service, $response->status(), "{$this->settings->service}: GET {$path} answered {$response->status()}");
        }

        $body = $response->body();
        if (strlen($body) > self::MAX_RESPONSE_BYTES) {
            throw new ExternalServiceErrorException($this->settings->service, null, "{$this->settings->service}: GET {$path} response is larger than " . self::MAX_RESPONSE_BYTES . ' bytes');
        }

        $data = json_decode($body, true);
        if (! is_array($data)) {
            throw new ExternalServiceErrorException($this->settings->service, null, "{$this->settings->service}: GET {$path} response is not a JSON object");
        }

        return $data;
    }

    private function request(): PendingRequest
    {
        $request = $this->http->baseUrl($this->settings->baseUrl)
            ->acceptJson()
            ->connectTimeout($this->settings->timeoutSeconds)
            ->timeout($this->settings->timeoutSeconds)
            ->retry(self::MAX_ATTEMPTS, $this->pauseMilliseconds(...), $this->isTemporary(...), throw: false);

        $requestId = Context::get(ContextKeyEnum::REQUEST_ID->value);
        if (is_string($requestId)) {
            $request->withHeaders([HeaderEnum::REQUEST_ID->value => $requestId]);
        }

        return $request;
    }

    /**
     * Экспоненциальная пауза с джиттером: попытки параллельных запросов не совпадают по времени.
     */
    private function pauseMilliseconds(int $attempt): int
    {
        $pause = self::BASE_PAUSE_MS * 2 ** ($attempt - 1);

        return $pause + random_int(0, $pause);
    }

    /**
     * Повторяется только идемпотентный GET и только временная ошибка: обрыв соединения или 502/503/504.
     */
    private function isTemporary(Throwable $exception, PendingRequest $request, ?string $method): bool
    {
        if ($method !== Request::METHOD_GET) {
            return false;
        }

        if ($exception instanceof ConnectionException) {
            return true;
        }

        return $exception instanceof RequestException && in_array($exception->response->status(), self::TEMPORARY_STATUSES, true);
    }

    /**
     * Laravel отдаёт таймаут и отказ соединения одним ConnectionException; вид сбоя — по исключению Guzzle внутри.
     */
    private function connectionFailure(ConnectionException $e): ExternalServiceException
    {
        $previous = $e->getPrevious();
        if ($previous instanceof ConnectTimeoutException || $previous instanceof NetworkTimeoutException || $previous instanceof ResponseTimeoutException) {
            return new ExternalServiceTimeoutException($this->settings->service, "{$this->settings->service}: timeout", $e);
        }

        return new ExternalServiceUnavailableException($this->settings->service, "{$this->settings->service}: connection failed", $e);
    }
}
