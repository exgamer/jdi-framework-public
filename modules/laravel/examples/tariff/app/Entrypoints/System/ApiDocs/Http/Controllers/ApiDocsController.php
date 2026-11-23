<?php

declare(strict_types=1);

namespace App\Entrypoints\System\ApiDocs\Http\Controllers;

use App\Http\Controllers\Controller;
use Illuminate\Http\JsonResponse;

/**
 * Схема API (api/openapi.json) по `GET /api-docs/openapi.json`; маршрут есть, только когда API_DOCS_ENABLED=true.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class ApiDocsController extends Controller
{
    /**
     * @param array<string, mixed> $schema разобранный api/openapi.json
     */
    public function __construct(
        private readonly array $schema,
    ) {
    }

    public function show(): JsonResponse
    {
        return response()->json($this->schema);
    }
}
