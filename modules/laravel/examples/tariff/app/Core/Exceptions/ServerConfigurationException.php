<?php

declare(strict_types=1);

namespace App\Core\Exceptions;

use RuntimeException;

/**
 * Приложение собрано или настроено неверно (нет обязательной настройки, маршрут без нужного middleware) — 500 и отчёт в трекер.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class ServerConfigurationException extends RuntimeException
{
}
