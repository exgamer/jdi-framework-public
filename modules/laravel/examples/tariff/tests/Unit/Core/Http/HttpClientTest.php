<?php

declare(strict_types=1);

namespace Tests\Unit\Core\Http;

use App\Core\Http\Client\ExternalServiceErrorException;
use App\Core\Http\Client\ExternalServiceTimeoutException;
use App\Core\Http\Client\ExternalServiceUnavailableException;
use App\Core\Http\Client\HttpClient;
use App\Core\Http\Client\HttpClientSettings;
use App\Core\Logging\ContextKeyEnum;
use GuzzleHttp\Exception\ConnectException;
use GuzzleHttp\Exception\ConnectTimeoutException;
use GuzzleHttp\Promise\Create;
use Illuminate\Http\Client\Factory;
use Illuminate\Http\Client\Request;
use Illuminate\Support\Facades\Context;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Sleep;
use Tests\TestCase;

/**
 * Клиент внешнего сервиса: повтор только GET на временной ошибке, вид сбоя — по типу, `X-Request-ID` — дальше.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class HttpClientTest extends TestCase
{
    protected function setUp(): void
    {
        parent::setUp();

        Sleep::fake();
    }

    public function test_temporary_error_is_retried_then_succeeds(): void
    {
        Http::fake(['*' => Http::sequence()->push('', 503)->push(['ok' => true])]);

        self::assertSame(['ok' => true], $this->client()->getJson('/x'));
        Http::assertSentCount(2);
    }

    public function test_client_error_is_not_retried(): void
    {
        Http::fake(['*' => Http::response('', 400)]);

        try {
            $this->client()->getJson('/x');
            self::fail('400 must be an external error');
        } catch (ExternalServiceErrorException $e) {
            self::assertSame(400, $e->status);
            Http::assertSentCount(1);
        }
    }

    public function test_persistent_server_error_stops_after_attempts(): void
    {
        Http::fake(['*' => Http::response('', 502)]);

        $this->expectException(ExternalServiceErrorException::class);

        try {
            $this->client()->getJson('/x');
        } finally {
            Http::assertSentCount(3);
        }
    }

    public function test_not_json_object_is_external_error(): void
    {
        Http::fake(['*' => Http::response('<html>')]);

        $this->expectException(ExternalServiceErrorException::class);

        $this->client()->getJson('/x');
    }

    public function test_refused_connection_is_unavailable(): void
    {
        Http::fake(['*' => static fn (Request $request) => Create::rejectionFor(new ConnectException('refused', $request->toPsrRequest()))]);

        $this->expectException(ExternalServiceUnavailableException::class);

        $this->client()->getJson('/x');
    }

    public function test_timeout_is_timeout(): void
    {
        Http::fake(['*' => static fn (Request $request) => Create::rejectionFor(new ConnectTimeoutException('timed out', $request->toPsrRequest()))]);

        $this->expectException(ExternalServiceTimeoutException::class);

        $this->client()->getJson('/x');
    }

    public function test_request_id_is_passed_on(): void
    {
        Context::add(ContextKeyEnum::REQUEST_ID->value, 'req-1');
        Http::fake(['*' => Http::response(['ok' => true])]);

        $this->client()->getJson('/x');

        Http::assertSent(static fn (Request $request): bool => $request->header('X-Request-ID') === ['req-1']);
    }

    private function client(): HttpClient
    {
        return new HttpClient($this->app->make(Factory::class), new HttpClientSettings('test', 'http://service.test', 1));
    }
}
