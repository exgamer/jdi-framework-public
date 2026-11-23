<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Billing\Tariff\Http\Controllers;

use App\Core\Exceptions\ServerConfigurationException;
use App\Core\Exceptions\ValidationException;
use App\Core\Http\Client\ExternalServiceException;
use App\Core\Http\Pagination\Page;
use App\Core\Http\Responses\PaginatedResponse;
use App\Domains\Billing\Tariff\Commands\DeactivateTariffCommand;
use App\Domains\Billing\Tariff\Commands\DeactivateTariffsCommand;
use App\Domains\Billing\Tariff\Commands\SetDefaultTariffCommand;
use App\Domains\Billing\Tariff\Exceptions\TariffInactiveException;
use App\Domains\Billing\Tariff\Exceptions\TariffNotFoundException;
use App\Domains\Billing\Tariff\Exceptions\TariffStateChangedException;
use App\Domains\Billing\Tariff\Services\TariffServiceInterface;
use App\Entrypoints\Admin\Billing\Tariff\Http\Mappers\TariffRequestMapper;
use App\Entrypoints\Admin\Billing\Tariff\Http\Requests\CreateRequest;
use App\Entrypoints\Admin\Billing\Tariff\Http\Requests\DeactivateManyRequest;
use App\Entrypoints\Admin\Billing\Tariff\Http\Requests\IndexRequest;
use App\Entrypoints\Admin\Billing\Tariff\Http\Requests\TariffIdRequest;
use App\Entrypoints\Admin\Billing\Tariff\Http\Requests\UpdateRequest;
use App\Entrypoints\Admin\Billing\Tariff\Http\Responses\TariffResponse;
use App\Entrypoints\Admin\Http\AdminRequestContext;
use App\Http\Controllers\Controller;
use App\Workflows\Billing\Tariff\CreateTariffWorkflow;
use Illuminate\Http\JsonResponse;
use OpenApi\Attributes as OA;
use Symfony\Component\HttpFoundation\Response;
use Symfony\Component\HttpKernel\Exception\AccessDeniedHttpException;
use Throwable;

/**
 * HTTP админки тарифов: список, просмотр, создание, частичное изменение, удаление, переходы «по умолчанию» и «отключён»
 * (по одному и выбранных списком).
 * Скоуп партнёров — из resolve.admin.partners, права — `can:` на маршрутах.
 *
 * @author Имя Фамилия <name@example.com>
 */
#[OA\Tag(name: 'admin-tariff', description: 'Тарифы партнёров в админке')]
final class TariffController extends Controller
{
    public function __construct(
        private readonly TariffServiceInterface $tariffService,
        private readonly CreateTariffWorkflow $createTariffWorkflow,
        private readonly SetDefaultTariffCommand $setDefaultTariffCommand,
        private readonly DeactivateTariffCommand $deactivateTariffCommand,
        private readonly DeactivateTariffsCommand $deactivateTariffsCommand,
    ) {
    }

    /**
     * @throws ServerConfigurationException
     */
    #[OA\Get(
        path: '/admin/v1/tariffs',
        description: 'Только тарифы партнёров администратора, новые первыми; partner_id чужого партнёра — 403',
        summary: 'Список тарифов',
        security: [['BearerAuth' => []]],
        tags: ['admin-tariff'],
        parameters: [
            new OA\Parameter(name: 'partner_id', description: 'ID партнёра', in: 'query', required: false, schema: new OA\Schema(type: 'integer', minimum: 1)),
            new OA\Parameter(name: 'page', description: 'Страница, 0 — первая', in: 'query', required: false, schema: new OA\Schema(type: 'integer', maximum: Page::MAX_PAGE, minimum: 0)),
            new OA\Parameter(name: 'per_page', description: 'Записей на странице, 0 — ' . Page::DEFAULT_PER_PAGE, in: 'query', required: false, schema: new OA\Schema(type: 'integer', maximum: Page::MAX_PER_PAGE, minimum: 0)),
        ],
        responses: [
            new OA\Response(
                response: 200,
                description: 'Страница тарифов',
                content: new OA\JsonContent(properties: [
                    new OA\Property(property: 'data', type: 'array', items: new OA\Items(ref: '#/components/schemas/Tariff')),
                    new OA\Property(property: 'meta', ref: '#/components/schemas/ListMeta'),
                ]),
            ),
            new OA\Response(ref: '#/components/responses/Unauthorized', response: 401),
            new OA\Response(ref: '#/components/responses/Forbidden', response: 403),
            new OA\Response(ref: '#/components/responses/ValidationFailed', response: 422),
            new OA\Response(ref: '#/components/responses/ServerError', response: 500),
        ],
    )]
    public function index(IndexRequest $request): JsonResponse
    {
        $page = Page::fromValidated($request->validated());
        $search = TariffRequestMapper::toSearch($request, $page, AdminRequestContext::partnerIds($request));
        $tariffs = $this->tariffService->paginate($search);

        $items = [];
        foreach ($tariffs->items as $tariff) {
            $items[] = new TariffResponse($tariff);
        }

        return response()->json(new PaginatedResponse($items, $page, $tariffs->total));
    }

    /**
     * @throws ServerConfigurationException
     * @throws TariffNotFoundException
     */
    #[OA\Get(
        path: '/admin/v1/tariffs/{id}',
        description: 'Тариф чужого партнёра — 404, как несуществующий',
        summary: 'Тариф по ID',
        security: [['BearerAuth' => []]],
        tags: ['admin-tariff'],
        parameters: [new OA\Parameter(name: 'id', description: 'ID тарифа', in: 'path', required: true, schema: new OA\Schema(type: 'integer', minimum: 1))],
        responses: [
            new OA\Response(response: 200, description: 'Тариф', content: new OA\JsonContent(properties: [new OA\Property(property: 'data', ref: '#/components/schemas/Tariff')])),
            new OA\Response(ref: '#/components/responses/Unauthorized', response: 401),
            new OA\Response(ref: '#/components/responses/Forbidden', response: 403),
            new OA\Response(ref: '#/components/responses/NotFound', response: 404),
            new OA\Response(ref: '#/components/responses/ValidationFailed', response: 422),
            new OA\Response(ref: '#/components/responses/ServerError', response: 500),
        ],
    )]
    public function view(TariffIdRequest $request): JsonResponse
    {
        $tariff = $this->tariffService->getById($request->id(), AdminRequestContext::partnerIds($request));

        return response()->json(new TariffResponse($tariff));
    }

    /**
     * @throws ServerConfigurationException
     * @throws ValidationException
     * @throws ExternalServiceException
     */
    #[OA\Post(
        path: '/admin/v1/tariffs',
        description: 'Тариф создаётся активным и не по умолчанию. Партнёр не найден или отключён, валюта не партнёра, цена выше лимита реестра — 422',
        summary: 'Создать тариф',
        security: [['BearerAuth' => []]],
        requestBody: new OA\RequestBody(required: true, content: new OA\JsonContent(ref: '#/components/schemas/TariffCreateRequest')),
        tags: ['admin-tariff'],
        responses: [
            new OA\Response(response: 201, description: 'Созданный тариф', content: new OA\JsonContent(properties: [new OA\Property(property: 'data', ref: '#/components/schemas/Tariff')])),
            new OA\Response(ref: '#/components/responses/BadRequest', response: 400),
            new OA\Response(ref: '#/components/responses/Unauthorized', response: 401),
            new OA\Response(ref: '#/components/responses/Forbidden', response: 403),
            new OA\Response(ref: '#/components/responses/PayloadTooLarge', response: 413),
            new OA\Response(ref: '#/components/responses/UnsupportedMediaType', response: 415),
            new OA\Response(ref: '#/components/responses/ValidationFailed', response: 422),
            new OA\Response(ref: '#/components/responses/ServerError', response: 500),
            new OA\Response(ref: '#/components/responses/BadGateway', response: 502),
            new OA\Response(ref: '#/components/responses/ServiceUnavailable', response: 503),
            new OA\Response(ref: '#/components/responses/GatewayTimeout', response: 504),
        ],
    )]
    public function create(CreateRequest $request): JsonResponse
    {
        $dto = TariffRequestMapper::toNewTariff($request);
        $partnerIds = AdminRequestContext::partnerIds($request);
        // Сверка того же значения, что проверила resolve.admin.partners: запись в чужого партнёра — 403 и здесь
        if ($partnerIds !== null && ! in_array($dto->partnerId, $partnerIds, true)) {
            throw new AccessDeniedHttpException('partner is out of admin scope');
        }

        $tariff = $this->createTariffWorkflow->execute($dto);

        return response()->json(new TariffResponse($tariff), Response::HTTP_CREATED);
    }

    /**
     * @throws ServerConfigurationException
     * @throws ValidationException
     * @throws TariffNotFoundException
     */
    #[OA\Patch(
        path: '/admin/v1/tariffs/{id}',
        description: 'Название и доп. время; поле не передано — не меняется. Тариф чужого партнёра — 404',
        summary: 'Изменить тариф',
        security: [['BearerAuth' => []]],
        requestBody: new OA\RequestBody(required: true, content: new OA\JsonContent(ref: '#/components/schemas/TariffUpdateRequest')),
        tags: ['admin-tariff'],
        parameters: [new OA\Parameter(name: 'id', description: 'ID тарифа', in: 'path', required: true, schema: new OA\Schema(type: 'integer', minimum: 1))],
        responses: [
            new OA\Response(response: 200, description: 'Тариф после изменения', content: new OA\JsonContent(properties: [new OA\Property(property: 'data', ref: '#/components/schemas/Tariff')])),
            new OA\Response(ref: '#/components/responses/BadRequest', response: 400),
            new OA\Response(ref: '#/components/responses/Unauthorized', response: 401),
            new OA\Response(ref: '#/components/responses/Forbidden', response: 403),
            new OA\Response(ref: '#/components/responses/NotFound', response: 404),
            new OA\Response(ref: '#/components/responses/PayloadTooLarge', response: 413),
            new OA\Response(ref: '#/components/responses/UnsupportedMediaType', response: 415),
            new OA\Response(ref: '#/components/responses/ValidationFailed', response: 422),
            new OA\Response(ref: '#/components/responses/ServerError', response: 500),
        ],
    )]
    public function update(UpdateRequest $request): JsonResponse
    {
        $tariff = $this->tariffService->update($request->id(), AdminRequestContext::partnerIds($request), TariffRequestMapper::toPatch($request));

        return response()->json(new TariffResponse($tariff));
    }

    /**
     * @throws ServerConfigurationException
     * @throws TariffNotFoundException
     */
    #[OA\Delete(
        path: '/admin/v1/tariffs/{id}',
        description: 'Мягкое удаление: тариф пропадает из списка и просмотра и перестаёт быть тарифом по умолчанию; чужой или уже удалённый — 404',
        summary: 'Удалить тариф',
        security: [['BearerAuth' => []]],
        tags: ['admin-tariff'],
        parameters: [new OA\Parameter(name: 'id', description: 'ID тарифа', in: 'path', required: true, schema: new OA\Schema(type: 'integer', minimum: 1))],
        responses: [
            new OA\Response(response: 204, description: 'Тариф удалён'),
            new OA\Response(ref: '#/components/responses/Unauthorized', response: 401),
            new OA\Response(ref: '#/components/responses/Forbidden', response: 403),
            new OA\Response(ref: '#/components/responses/NotFound', response: 404),
            new OA\Response(ref: '#/components/responses/ValidationFailed', response: 422),
            new OA\Response(ref: '#/components/responses/ServerError', response: 500),
        ],
    )]
    public function delete(TariffIdRequest $request): JsonResponse
    {
        $this->tariffService->delete($request->id(), AdminRequestContext::partnerIds($request));

        return response()->json(null, Response::HTTP_NO_CONTENT);
    }

    /**
     * @throws ServerConfigurationException
     * @throws ValidationException
     */
    #[OA\Post(
        path: '/admin/v1/tariffs/deactivate',
        description: 'Активные — отключаются и перестают быть тарифами по умолчанию, уже отключённые — без изменений; тариф, которого нет или он чужого партнёра, — 422 по ids без записи',
        summary: 'Отключить выбранные тарифы',
        security: [['BearerAuth' => []]],
        requestBody: new OA\RequestBody(required: true, content: new OA\JsonContent(ref: '#/components/schemas/TariffDeactivateManyRequest')),
        tags: ['admin-tariff'],
        responses: [
            new OA\Response(response: 204, description: 'Тарифы отключены'),
            new OA\Response(ref: '#/components/responses/BadRequest', response: 400),
            new OA\Response(ref: '#/components/responses/Unauthorized', response: 401),
            new OA\Response(ref: '#/components/responses/Forbidden', response: 403),
            new OA\Response(ref: '#/components/responses/PayloadTooLarge', response: 413),
            new OA\Response(ref: '#/components/responses/UnsupportedMediaType', response: 415),
            new OA\Response(ref: '#/components/responses/ValidationFailed', response: 422),
            new OA\Response(ref: '#/components/responses/ServerError', response: 500),
        ],
    )]
    public function deactivateMany(DeactivateManyRequest $request): JsonResponse
    {
        $this->deactivateTariffsCommand->execute($request->ids(), AdminRequestContext::partnerIds($request));

        return response()->json(null, Response::HTTP_NO_CONTENT);
    }

    /**
     * @throws ServerConfigurationException
     * @throws TariffNotFoundException
     * @throws TariffInactiveException
     * @throws TariffStateChangedException
     * @throws Throwable
     */
    #[OA\Post(
        path: '/admin/v1/tariffs/{id}/set-default',
        description: 'Флаг снимается с прежнего тарифа партнёра и ставится этому атомарно; отключённый или параллельная смена — 422',
        summary: 'Сделать тарифом по умолчанию',
        security: [['BearerAuth' => []]],
        tags: ['admin-tariff'],
        parameters: [new OA\Parameter(name: 'id', description: 'ID тарифа', in: 'path', required: true, schema: new OA\Schema(type: 'integer', minimum: 1))],
        responses: [
            new OA\Response(response: 200, description: 'Тариф после перехода', content: new OA\JsonContent(properties: [new OA\Property(property: 'data', ref: '#/components/schemas/Tariff')])),
            new OA\Response(ref: '#/components/responses/Unauthorized', response: 401),
            new OA\Response(ref: '#/components/responses/Forbidden', response: 403),
            new OA\Response(ref: '#/components/responses/NotFound', response: 404),
            new OA\Response(ref: '#/components/responses/ValidationFailed', response: 422),
            new OA\Response(ref: '#/components/responses/ServerError', response: 500),
        ],
    )]
    public function setDefault(TariffIdRequest $request): JsonResponse
    {
        $tariff = $this->setDefaultTariffCommand->execute($request->id(), AdminRequestContext::partnerIds($request));

        return response()->json(new TariffResponse($tariff));
    }

    /**
     * @throws ServerConfigurationException
     * @throws TariffNotFoundException
     * @throws TariffInactiveException
     * @throws TariffStateChangedException
     */
    #[OA\Post(
        path: '/admin/v1/tariffs/{id}/deactivate',
        description: 'Отключённый тариф не применяется к новым стоянкам и перестаёт быть тарифом по умолчанию; уже отключён — 422',
        summary: 'Отключить тариф',
        security: [['BearerAuth' => []]],
        tags: ['admin-tariff'],
        parameters: [new OA\Parameter(name: 'id', description: 'ID тарифа', in: 'path', required: true, schema: new OA\Schema(type: 'integer', minimum: 1))],
        responses: [
            new OA\Response(response: 200, description: 'Тариф после перехода', content: new OA\JsonContent(properties: [new OA\Property(property: 'data', ref: '#/components/schemas/Tariff')])),
            new OA\Response(ref: '#/components/responses/Unauthorized', response: 401),
            new OA\Response(ref: '#/components/responses/Forbidden', response: 403),
            new OA\Response(ref: '#/components/responses/NotFound', response: 404),
            new OA\Response(ref: '#/components/responses/ValidationFailed', response: 422),
            new OA\Response(ref: '#/components/responses/ServerError', response: 500),
        ],
    )]
    public function deactivate(TariffIdRequest $request): JsonResponse
    {
        $tariff = $this->deactivateTariffCommand->execute($request->id(), AdminRequestContext::partnerIds($request));

        return response()->json(new TariffResponse($tariff));
    }
}
