<?php

declare(strict_types=1);

namespace App\Core\Health;

use Throwable;

/**
 * Проверка обязательного ресурса для readiness; ресурс недоступен — исключение с причиной.
 *
 * @author Имя Фамилия <name@example.com>
 */
interface ReadinessProbeInterface
{
    /**
     * Имя ресурса в логе при сбое (database).
     */
    public function name(): string;

    /**
     * @throws Throwable
     */
    public function check(): void;
}
