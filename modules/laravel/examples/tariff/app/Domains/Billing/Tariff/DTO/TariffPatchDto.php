<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\DTO;

/**
 * Частичное обновление тарифа: null — поле не передано и не меняется; состояние тарифа здесь не меняется.
 *
 * @author Имя Фамилия <name@example.com>
 */
final readonly class TariffPatchDto
{
    public function __construct(
        public ?string $name,
        public ?int $graceMinutes,
    ) {
    }
}
