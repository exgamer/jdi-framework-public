<?php

declare(strict_types=1);

namespace App\Domains\Billing\VatRate\Services;

use App\Core\Exceptions\ValidationException;
use App\Domains\Billing\VatRate\DTO\NewVatRateDto;
use App\Domains\Billing\VatRate\Entities\VatRate;
use App\Domains\Billing\VatRate\Exceptions\VatRateNotFoundException;
use App\Domains\Billing\VatRate\Repositories\VatRateRepositoryInterface;
use App\Domains\Billing\VatRate\Validators\VatRateValidator;

/**
 * Ставки НДС: чтение по id, создание после проверки значений.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class VatRateService implements VatRateServiceInterface
{
    public function __construct(
        private readonly VatRateRepositoryInterface $repository,
    ) {
    }

    /**
     * @throws VatRateNotFoundException
     */
    public function getById(int $id): VatRate
    {
        $vatRate = $this->repository->getById($id);
        if ($vatRate === null) {
            throw new VatRateNotFoundException();
        }

        return $vatRate;
    }

    /**
     * @throws ValidationException
     */
    public function create(NewVatRateDto $dto): VatRate
    {
        $fields = VatRateValidator::validateNew($dto);
        if ($fields !== []) {
            throw new ValidationException($fields);
        }

        return $this->repository->create(VatRate::create($dto));
    }
}
