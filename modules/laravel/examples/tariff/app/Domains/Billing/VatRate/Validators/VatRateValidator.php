<?php

declare(strict_types=1);

namespace App\Domains\Billing\VatRate\Validators;

use App\Domains\Billing\VatRate\DTO\NewVatRateDto;

/**
 * Значения новой ставки НДС; ошибки по полям, исключение бросает вызывающий.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class VatRateValidator
{
    /** Ставка — не больше 100 % */
    public const MAX_PERCENT = 100;

    /**
     * @return array<string, string> поле => сообщение; пусто — нарушений нет
     */
    public static function validateNew(NewVatRateDto $dto): array
    {
        $fields = [];

        if (trim($dto->name) === '') {
            $fields['name'] = 'название обязательно';
        }

        if ($dto->percent < 0 || $dto->percent > self::MAX_PERCENT) {
            $fields['percent'] = 'ставка — от 0 до ' . self::MAX_PERCENT . ' %';
        }

        return $fields;
    }
}
