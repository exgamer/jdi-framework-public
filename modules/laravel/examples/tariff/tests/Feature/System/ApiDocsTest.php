<?php

declare(strict_types=1);

namespace Tests\Feature\System;

use Illuminate\Routing\Route;
use OpenApi\Generator;
use Tests\Feature\FeatureTestCase;

/**
 * Схема API: api/openapi.json совпадает с атрибутами кода, маршруты схемы и приложения совпадают, на проде схемы нет.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class ApiDocsTest extends FeatureTestCase
{
    private const SCHEMA = __DIR__ . '/../../../api/openapi.json';

    private const ENV = 'API_DOCS_ENABLED';

    public function test_stored_schema_matches_code_attributes(): void
    {
        $generated = (new Generator())->generate([app_path()]);
        self::assertNotNull($generated);

        self::assertSame(
            json_decode($generated->toJson(), true),
            $this->storedSchema(),
            'api/openapi.json устарел: composer api-docs',
        );
    }

    public function test_schema_operations_match_registered_routes(): void
    {
        $documented = [];
        foreach ($this->storedSchema()['paths'] ?? [] as $path => $operations) {
            foreach (array_keys($operations) as $method) {
                $documented[] = strtoupper($method) . ' ' . $path;
            }
        }

        $registered = [];
        foreach ($this->app['router']->getRoutes()->getRoutes() as $route) {
            $registered = [...$registered, ...$this->operations($route)];
        }

        sort($documented);
        sort($registered);
        self::assertSame($registered, $documented);
    }

    public function test_docs_route_is_absent_by_default(): void
    {
        $this->get('/api-docs/openapi.json')->assertNotFound();
    }

    public function test_docs_route_serves_schema_when_enabled(): void
    {
        $this->setDocsEnabled('true');
        $this->refreshApplication();

        try {
            $this->get('/api-docs/openapi.json')
                ->assertOk()
                ->assertHeader('Content-Type', 'application/json; charset=utf-8')
                ->assertJsonPath('info.title', 'parking-service');
        } finally {
            $this->setDocsEnabled('false');
        }
    }

    /**
     * @return array<string, mixed>
     */
    private function storedSchema(): array
    {
        $schema = json_decode((string) file_get_contents(self::SCHEMA), true);
        self::assertIsArray($schema);

        return $schema;
    }

    /**
     * Операции маршрута как в схеме: `GET /admin/v1/tariffs/{id}`; HEAD Laravel добавляет к GET сам.
     *
     * @return list<string>
     */
    private function operations(Route $route): array
    {
        $operations = [];
        foreach ($route->methods() as $method) {
            if ($method !== 'HEAD') {
                $operations[] = $method . ' /' . ltrim($route->uri(), '/');
            }
        }

        return $operations;
    }

    private function setDocsEnabled(string $value): void
    {
        putenv(self::ENV . "={$value}");
        $_ENV[self::ENV] = $value;
        $_SERVER[self::ENV] = $value;
    }
}
