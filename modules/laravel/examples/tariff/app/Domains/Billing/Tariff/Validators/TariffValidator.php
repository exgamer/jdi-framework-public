<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\Validators;

use App\Domains\Billing\Tariff\DTO\NewTariffDto;
use App\Domains\Billing\Tariff\DTO\TariffPatchDto;

/**
 * Значения входа тарифа без данных хранилища; проверки по данным (партнёр, валюта, лимит цены) — у вызывающего.
 * Возвращает ошибки по полям, исключение бросает вызывающий.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TariffValidator
{
    /** Доп. время на выезд — не больше суток */
    public const MAX_GRACE_MINUTES = 1440;

    /**
     * @return array<string, string> поле => сообщение; пусто — нарушений нет
     */
    public static function validateNew(NewTariffDto $dto): array
    {
        $fields = [];

        if (trim($dto->name) === '') {
            $fields['name'] = 'название обязательно';
        }

        if ($dto->price <= 0) {
            $fields['price'] = 'цена должна быть больше нуля';
        }

        if ($dto->graceMinutes < 0 || $dto->graceMinutes > self::MAX_GRACE_MINUTES) {
            $fields['grace_minutes'] = 'доп. время — от 0 до ' . self::MAX_GRACE_MINUTES . ' минут';
        }

        return $fields;
    }

    /**
     * Проверяются только переданные поля.
     *
     * @return array<string, string>
     */
    public static function validatePatch(TariffPatchDto $patch): array
    {
        $fields = [];

        if ($patch->name !== null && trim($patch->name) === '') {
            $fields['name'] = 'название не может быть пустым';
        }

        if ($patch->graceMinutes !== null && ($patch->graceMinutes < 0 || $patch->graceMinutes > self::MAX_GRACE_MINUTES)) {
            $fields['grace_minutes'] = 'доп. время — от 0 до ' . self::MAX_GRACE_MINUTES . ' минут';
        }

        return $fields;
    }
}
