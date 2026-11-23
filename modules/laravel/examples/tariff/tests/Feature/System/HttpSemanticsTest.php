<?php

declare(strict_types=1);

namespace Tests\Feature\System;

use Tests\Feature\FeatureTestCase;

/**
 * Ответы маршрутизатора и заголовки: JSON формата API, 405 с Allow, nosniff, кодировка, сквозной id запроса.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class HttpSemanticsTest extends FeatureTestCase
{
    public function test_unknown_route_is_json_404(): void
    {
        $this->get('/nope')
            ->assertNotFound()
            ->assertExactJson(['error' => ['code' => 'not_found', 'message' => 'не найдено']]);
    }

    public function test_wrong_method_is_405_with_allow(): void
    {
        $response = $this->delete('/admin/v1/tariffs');

        $response->assertStatus(405)->assertJsonPath('error.code', 'method_not_allowed');
        self::assertStringContainsString('POST', (string) $response->headers->get('Allow'));
    }

    public function test_response_headers(): void
    {
        $response = $this->get('/health/live');

        $response->assertOk()
            ->assertHeader('X-Content-Type-Options', 'nosniff')
            ->assertHeader('Content-Type', 'application/json; charset=utf-8');
        self::assertMatchesRegularExpression('/^[0-9a-f-]{36}$/', (string) $response->headers->get('X-Request-ID'));
    }

    public function test_incoming_request_id_is_kept_and_unsafe_is_replaced(): void
    {
        $this->get('/health/live', ['X-Request-ID' => 'abc-123'])->assertHeader('X-Request-ID', 'abc-123');

        $replaced = $this->get('/health/live', ['X-Request-ID' => "bad\nvalue"])->headers->get('X-Request-ID');
        self::assertNotSame("bad\nvalue", $replaced);
    }
}
