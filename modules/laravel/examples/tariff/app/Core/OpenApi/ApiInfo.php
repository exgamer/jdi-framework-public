<?php

declare(strict_types=1);

namespace App\Core\OpenApi;

use OpenApi\Attributes as OA;

/**
 * Шапка схемы API (api/openapi.json): описание сервиса и схема аутентификации.
 *
 * @author Имя Фамилия <name@example.com>
 */
#[OA\Info(
    version: '1.0.0',
    description: 'Тарифы партнёров парковок: админка. Запись — {"data": {...}}, список — {"data": [...], "meta": {...}}, ошибка — {"error": {...}}.',
    title: 'parking-service',
)]
#[OA\SecurityScheme(securityScheme: 'BearerAuth', type: 'http', description: 'JWT RS256 сервиса авторизации', bearerFormat: 'JWT', scheme: 'bearer')]
#[OA\Schema(
    schema: 'Error',
    required: ['error'],
    properties: [
        new OA\Property(
            property: 'error',
            required: ['code', 'message'],
            properties: [
                new OA\Property(property: 'code', description: 'Код ошибки по статусу', type: 'string', example: 'validation_failed'),
                new OA\Property(property: 'message', description: 'Текст для клиента', type: 'string', example: 'данные не прошли проверку'),
                new OA\Property(property: 'fields', description: 'Только у 422 по полям: поле => сообщение', type: 'object', example: ['price' => 'цена выше лимита партнёра (500)'], additionalProperties: new OA\AdditionalProperties(type: 'string')),
            ],
            type: 'object',
        ),
    ],
    type: 'object',
)]
#[OA\Schema(
    schema: 'ListMeta',
    required: ['page', 'per_page', 'total'],
    properties: [
        new OA\Property(property: 'page', type: 'integer', example: 1),
        new OA\Property(property: 'per_page', type: 'integer', example: 20),
        new OA\Property(property: 'total', description: 'Всего записей по фильтру', type: 'integer', example: 42),
    ],
    type: 'object',
)]
#[OA\Response(response: 'BadRequest', description: 'Тело запроса не разобрано: не JSON или не один объект', content: new OA\JsonContent(ref: '#/components/schemas/Error'))]
#[OA\Response(response: 'Unauthorized', description: 'Нет токена или он не принят', content: new OA\JsonContent(ref: '#/components/schemas/Error'))]
#[OA\Response(response: 'Forbidden', description: 'Нет права на операцию или id владельца в запросе вне скоупа администратора', content: new OA\JsonContent(ref: '#/components/schemas/Error'))]
#[OA\Response(response: 'NotFound', description: 'Запись не найдена или вне скоупа администратора', content: new OA\JsonContent(ref: '#/components/schemas/Error'))]
#[OA\Response(response: 'PayloadTooLarge', description: 'Тело больше 1 МБ', content: new OA\JsonContent(ref: '#/components/schemas/Error'))]
#[OA\Response(response: 'UnsupportedMediaType', description: 'Тело не application/json', content: new OA\JsonContent(ref: '#/components/schemas/Error'))]
#[OA\Response(response: 'ValidationFailed', description: 'Формат поля, id пути или бизнес-правило', content: new OA\JsonContent(ref: '#/components/schemas/Error'))]
#[OA\Response(response: 'ServerError', description: 'Сбой сервиса', content: new OA\JsonContent(ref: '#/components/schemas/Error'))]
#[OA\Response(response: 'BadGateway', description: 'Внешний сервис ответил ошибкой или мусором', content: new OA\JsonContent(ref: '#/components/schemas/Error'))]
#[OA\Response(response: 'ServiceUnavailable', description: 'Сервис или внешний сервис недоступен', content: new OA\JsonContent(ref: '#/components/schemas/Error'))]
#[OA\Response(response: 'GatewayTimeout', description: 'Внешний сервис не ответил вовремя', content: new OA\JsonContent(ref: '#/components/schemas/Error'))]
final class ApiInfo
{
}
