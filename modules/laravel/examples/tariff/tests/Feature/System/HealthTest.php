<?php

declare(strict_types=1);

namespace Tests\Feature\System;

use App\Core\Health\ReadinessProbeInterface;
use App\Entrypoints\System\Health\Http\Controllers\HealthController;
use RuntimeException;
use Tests\Feature\FeatureTestCase;

/**
 * Пробы: liveness без зависимостей и с версией сборки, readiness — 503 без причины в ответе.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class HealthTest extends FeatureTestCase
{
    public function test_live_reports_build(): void
    {
        config(['app.version' => '1.2.3', 'app.commit' => 'abc']);

        $this->get('/health/live')
            ->assertOk()
            ->assertExactJson(['data' => ['status' => 'ok', 'version' => '1.2.3', 'commit' => 'abc']]);
    }

    public function test_ready_with_failed_probe_is_503_without_reason(): void
    {
        $probe = new class () implements ReadinessProbeInterface {
            public function name(): string
            {
                return 'database';
            }

            public function check(): void
            {
                throw new RuntimeException('connection refused to db.internal:5432');
            }
        };
        $this->app->when(HealthController::class)->needs('$probes')->give([$probe]);

        $response = $this->get('/health/ready');

        $response->assertStatus(503)->assertJsonPath('error.code', 'service_unavailable');
        self::assertStringNotContainsString('db.internal', (string) $response->getContent());
    }

    public function test_ready_without_failures_is_ok(): void
    {
        $this->get('/health/ready')->assertOk()->assertJsonPath('data.status', 'ok');
    }
}
