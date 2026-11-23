<?php

declare(strict_types=1);

namespace App\Core\Http\Client;

/**
 * Настройки клиента одного внешнего сервиса из конфига.
 *
 * @author Имя Фамилия <name@example.com>
 */
final readonly class HttpClientSettings
{
    /**
     * @param string $service имя сервиса для ошибок и логов (cityparking)
     * @param string $baseUrl без хвостового `/`, нормализован при чтении конфига
     * @param int $timeoutSeconds таймаут одной попытки
     */
    public function __construct(
        public string $service,
        public string $baseUrl,
        public int $timeoutSeconds,
    ) {
    }
}
