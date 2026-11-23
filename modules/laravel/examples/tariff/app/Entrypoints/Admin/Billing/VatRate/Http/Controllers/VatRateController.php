<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Billing\VatRate\Http\Controllers;

use App\Core\Exceptions\ValidationException;
use App\Domains\Billing\VatRate\DTO\NewVatRateDto;
use App\Domains\Billing\VatRate\Exceptions\VatRateNotFoundException;
use App\Domains\Billing\VatRate\Services\VatRateServiceInterface;
use App\Entrypoints\Admin\Billing\VatRate\Http\Requests\CreateRequest;
use App\Entrypoints\Admin\Billing\VatRate\Http\Requests\VatRateIdRequest;
use App\Entrypoints\Admin\Billing\VatRate\Http\Responses\VatRateResponse;
use App\Http\Controllers\Controller;
use Illuminate\Http\JsonResponse;
use OpenApi\Attributes as OA;
use Symfony\Component\HttpFoundation\Response;

/**
 * HTTP админки ставок НДС: просмотр и создание; права — `can:` на маршрутах.
 *
 * @author Имя Фамилия <name@example.com>
 */
#[OA\Tag(name: 'admin-vat-rate', description: 'Ставки НДС в админке')]
final class VatRateController extends Controller
{
    public function __construct(
        private readonly VatRateServiceInterface $vatRateService,
    ) {
    }

    /**
     * @throws VatRateNotFoundException
     */
    #[OA\Get(
        path: '/admin/v1/vat-rates/{id}',
        summary: 'Ставка НДС по ID',
        security: [['BearerAuth' => []]],
        tags: ['admin-vat-rate'],
        parameters: [new OA\Parameter(name: 'id', description: 'ID ставки', in: 'path', required: true, schema: new OA\Schema(type: 'integer', minimum: 1))],
        responses: [
            new OA\Response(response: 200, description: 'Ставка НДС', content: new OA\JsonContent(properties: [new OA\Property(property: 'data', ref: '#/components/schemas/VatRate')])),
            new OA\Response(ref: '#/components/responses/Unauthorized', response: 401),
            new OA\Response(ref: '#/components/responses/Forbidden', response: 403),
            new OA\Response(ref: '#/components/responses/NotFound', response: 404),
            new OA\Response(ref: '#/components/responses/ValidationFailed', response: 422),
            new OA\Response(ref: '#/components/responses/ServerError', response: 500),
        ],
    )]
    public function view(VatRateIdRequest $request): JsonResponse
    {
        return response()->json(new VatRateResponse($this->vatRateService->getById($request->id())));
    }

    /**
     * @throws ValidationException
     */
    #[OA\Post(
        path: '/admin/v1/vat-rates',
        summary: 'Создать ставку НДС',
        security: [['BearerAuth' => []]],
        requestBody: new OA\RequestBody(required: true, content: new OA\JsonContent(ref: '#/components/schemas/VatRateCreateRequest')),
        tags: ['admin-vat-rate'],
        responses: [
            new OA\Response(response: 201, description: 'Созданная ставка НДС', content: new OA\JsonContent(properties: [new OA\Property(property: 'data', ref: '#/components/schemas/VatRate')])),
            new OA\Response(ref: '#/components/responses/BadRequest', response: 400),
            new OA\Response(ref: '#/components/responses/Unauthorized', response: 401),
            new OA\Response(ref: '#/components/responses/Forbidden', response: 403),
            new OA\Response(ref: '#/components/responses/PayloadTooLarge', response: 413),
            new OA\Response(ref: '#/components/responses/UnsupportedMediaType', response: 415),
            new OA\Response(ref: '#/components/responses/ValidationFailed', response: 422),
            new OA\Response(ref: '#/components/responses/ServerError', response: 500),
        ],
    )]
    public function create(CreateRequest $request): JsonResponse
    {
        $validated = $request->validated();
        $vatRate = $this->vatRateService->create(new NewVatRateDto(
            name: (string) $validated['name'],
            percent: (int) $validated['percent'],
        ));

        return response()->json(new VatRateResponse($vatRate), Response::HTTP_CREATED);
    }
}
