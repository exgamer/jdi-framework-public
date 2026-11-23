<?php

declare(strict_types=1);

namespace App\Core\Logging;

use Monolog\LogRecord;
use Monolog\Processor\ProcessorInterface;

/**
 * Имя сервиса в каждой записи лога (`extra.service`): логи всех сервисов идут в одно хранилище.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class ServiceNameProcessor implements ProcessorInterface
{
    public function __construct(
        private readonly string $service,
    ) {
    }

    public function __invoke(LogRecord $record): LogRecord
    {
        return $record->with(extra: [...$record->extra, 'service' => $this->service]);
    }
}
