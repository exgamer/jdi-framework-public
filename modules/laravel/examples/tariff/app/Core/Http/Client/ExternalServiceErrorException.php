<?php

declare(strict_types=1);

namespace App\Core\Http\Client;

/**
 * Внешний сервис ответил ошибкой (не 2xx) или ответ не разобран — 502.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class ExternalServiceErrorException extends ExternalServiceException
{
    /**
     * @param ?int $status код ответа сервиса; null — ответ 2xx, но тело не разобрано
     */
    public function __construct(
        string $service,
        public readonly ?int $status,
        string $message,
    ) {
        parent::__construct($service, $message);
    }
}
