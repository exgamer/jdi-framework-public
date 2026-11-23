<?php

declare(strict_types=1);

namespace App\Domains\Billing\VatRate\Services;

use App\Core\Exceptions\ValidationException;
use App\Domains\Billing\VatRate\DTO\NewVatRateDto;
use App\Domains\Billing\VatRate\Entities\VatRate;
use App\Domains\Billing\VatRate\Exceptions\VatRateNotFoundException;

/**
 * Чтение и создание ставок НДС.
 *
 * @author Имя Фамилия <name@example.com>
 */
interface VatRateServiceInterface
{
    /**
     * @throws VatRateNotFoundException
     */
    public function getById(int $id): VatRate;

    /**
     * @throws ValidationException нарушены значения — без записи
     */
    public function create(NewVatRateDto $dto): VatRate;
}
