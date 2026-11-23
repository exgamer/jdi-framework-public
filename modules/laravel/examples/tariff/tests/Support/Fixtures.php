<?php

declare(strict_types=1);

namespace Tests\Support;

use App\Common\Enums\CurrencyEnum;
use App\Domains\Billing\Tariff\DTO\NewTariffDto;
use App\Domains\Billing\Tariff\Entities\Tariff;
use App\Domains\Identity\Admin\Entities\Admin;
use App\Domains\Identity\Admin\Enums\AdminSystemRoleEnum;
use App\Domains\Identity\Partner\Entities\Partner;

/**
 * Записи для тестов: тарифы в нужном состоянии, партнёры, администраторы.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class Fixtures
{
    public static function activeTariff(int $id, int $partnerId): Tariff
    {
        return self::tariff($id, $partnerId, [false, true]);
    }

    public static function defaultTariff(int $id, int $partnerId): Tariff
    {
        return self::tariff($id, $partnerId, [true, true]);
    }

    public static function inactiveTariff(int $id, int $partnerId): Tariff
    {
        return self::tariff($id, $partnerId, [false, false]);
    }

    public static function newTariff(int $partnerId): NewTariffDto
    {
        return new NewTariffDto(partnerId: $partnerId, name: 'Стандарт', currency: CurrencyEnum::KZT, graceMinutes: 15, price: 500);
    }

    public static function partner(int $id): Partner
    {
        return new Partner(id: $id, isActive: true, currency: CurrencyEnum::KZT);
    }

    /**
     * @param list<string> $permissions
     * @param list<int> $partnerIds
     */
    public static function admin(int $id, array $permissions, array $partnerIds): Admin
    {
        return new Admin(id: $id, systemRoles: [], revokedAt: null, permissions: $permissions, partnerIds: $partnerIds);
    }

    public static function superAdmin(int $id): Admin
    {
        return new Admin(id: $id, systemRoles: [AdminSystemRoleEnum::SUPER_ADMIN], revokedAt: null, permissions: [], partnerIds: []);
    }

    /**
     * @param array{bool, bool} $state [по умолчанию, активен]
     */
    private static function tariff(int $id, int $partnerId, array $state): Tariff
    {
        return new Tariff(
            id: $id,
            partnerId: $partnerId,
            name: "Тариф {$id}",
            currency: CurrencyEnum::KZT,
            graceMinutes: 15,
            price: 500,
            isDefault: $state[0],
            isActive: $state[1],
        );
    }
}
