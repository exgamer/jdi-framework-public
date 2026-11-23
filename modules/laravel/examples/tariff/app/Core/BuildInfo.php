<?php

declare(strict_types=1);

namespace App\Core;

/**
 * Версия и коммит сборки — из переменных образа (`APP_VERSION`, `APP_COMMIT`); пустые — сборка не из CI.
 *
 * @author Имя Фамилия <name@example.com>
 */
final readonly class BuildInfo
{
    public function __construct(
        public string $version,
        public string $commit,
    ) {
    }
}
