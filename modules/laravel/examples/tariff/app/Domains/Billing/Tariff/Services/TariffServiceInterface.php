<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\Services;

use App\Core\Exceptions\ValidationException;
use App\Domains\Billing\Tariff\DTO\TariffPageDto;
use App\Domains\Billing\Tariff\DTO\TariffPatchDto;
use App\Domains\Billing\Tariff\DTO\TariffSearchDto;
use App\Domains\Billing\Tariff\Entities\Tariff;
use App\Domains\Billing\Tariff\Exceptions\TariffNotFoundException;

/**
 * Чтение, правка и удаление тарифов в границах скоупа партнёров.
 *
 * @author Имя Фамилия <name@example.com>
 */
interface TariffServiceInterface
{
    /**
     * @param ?list<int> $partnerIds null — без ограничения
     *
     * @throws TariffNotFoundException нет или чужой
     */
    public function getById(int $id, ?array $partnerIds): Tariff;

    public function paginate(TariffSearchDto $search): TariffPageDto;

    /**
     * @param ?list<int> $partnerIds null — без ограничения
     *
     * @throws ValidationException нарушены значения патча — без чтения и записи
     * @throws TariffNotFoundException нет или чужой
     */
    public function update(int $id, ?array $partnerIds, TariffPatchDto $patch): Tariff;

    /**
     * Мягкое удаление: доступ — чтением со скоупом, удаление — по id.
     *
     * @param ?list<int> $partnerIds null — без ограничения
     *
     * @throws TariffNotFoundException нет, чужой или уже удалён
     */
    public function delete(int $id, ?array $partnerIds): void;
}
