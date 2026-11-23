<?php

declare(strict_types=1);

namespace App\Entrypoints\System\Health\Http\Controllers;

use App\Core\BuildInfo;
use App\Core\Health\ReadinessProbeInterface;
use App\Http\Controllers\Controller;
use Illuminate\Http\JsonResponse;
use OpenApi\Attributes as OA;
use Psr\Log\LoggerInterface;
use Symfony\Component\HttpKernel\Exception\ServiceUnavailableHttpException;
use Throwable;

/**
 * Пробы оркестратора: liveness без зависимостей, readiness — обязательные ресурсы. Без аутентификации, снаружи
 * закрываются на ingress.
 *
 * @author Имя Фамилия <name@example.com>
 */
#[OA\Tag(name: 'system', description: 'Служебные маршруты')]
#[OA\Schema(
    schema: 'Health',
    required: ['status', 'version', 'commit'],
    properties: [
        new OA\Property(property: 'status', type: 'string', example: 'ok'),
        new OA\Property(property: 'version', description: 'Версия сборки; пусто — сборка не из CI', type: 'string', example: '1.0.0'),
        new OA\Property(property: 'commit', type: 'string', example: '3f9a2c1'),
    ],
    type: 'object',
)]
final class HealthController extends Controller
{
    /**
     * @param iterable<ReadinessProbeInterface> $probes
     */
    public function __construct(
        private readonly BuildInfo $buildInfo,
        private readonly iterable $probes,
        private readonly LoggerInterface $logger,
    ) {
    }

    #[OA\Get(
        path: '/health/live',
        summary: 'Liveness',
        tags: ['system'],
        responses: [new OA\Response(response: 200, description: 'Сервис жив', content: new OA\JsonContent(properties: [new OA\Property(property: 'data', ref: '#/components/schemas/Health')]))],
    )]
    public function live(): JsonResponse
    {
        return response()->json($this->status());
    }

    /**
     * @throws ServiceUnavailableHttpException
     */
    #[OA\Get(
        path: '/health/ready',
        summary: 'Readiness',
        description: 'Ресурс недоступен — 503 без причины в ответе, причина — предупреждением в лог',
        tags: ['system'],
        responses: [
            new OA\Response(response: 200, description: 'Ресурсы доступны', content: new OA\JsonContent(properties: [new OA\Property(property: 'data', ref: '#/components/schemas/Health')])),
            new OA\Response(ref: '#/components/responses/ServiceUnavailable', response: 503),
        ],
    )]
    public function ready(): JsonResponse
    {
        foreach ($this->probes as $probe) {
            try {
                $probe->check();
            } catch (Throwable $e) {
                // Пробу зовут раз в несколько секунд: сбой — в лог, без трекера
                $this->logger->warning('readiness probe failed', ['probe' => $probe->name(), 'error' => $e->getMessage()]);

                throw new ServiceUnavailableHttpException();
            }
        }

        return response()->json($this->status());
    }

    /**
     * @return array{status: string, version: string, commit: string}
     */
    private function status(): array
    {
        return ['status' => 'ok', 'version' => $this->buildInfo->version, 'commit' => $this->buildInfo->commit];
    }
}
