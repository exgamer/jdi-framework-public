<?php

declare(strict_types=1);

namespace App\Common\Enums;

/**
 * Валюта расчётов (ISO 4217): общий словарь доменов billing и identity.
 *
 * @author Имя Фамилия <name@example.com>
 */
enum CurrencyEnum: string
{
    case KZT = 'KZT';
    case RUB = 'RUB';
    case USD = 'USD';
}
