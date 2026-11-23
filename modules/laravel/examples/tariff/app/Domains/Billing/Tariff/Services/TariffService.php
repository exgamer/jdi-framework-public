<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\Services;

use App\Core\Exceptions\ValidationException;
use App\Domains\Billing\Tariff\DTO\TariffPageDto;
use App\Domains\Billing\Tariff\DTO\TariffPatchDto;
use App\Domains\Billing\Tariff\DTO\TariffSearchDto;
use App\Domains\Billing\Tariff\Entities\Tariff;
use App\Domains\Billing\Tariff\Exceptions\TariffNotFoundException;
use App\Domains\Billing\Tariff\Repositories\TariffRepositoryInterface;
use App\Domains\Billing\Tariff\Validators\TariffValidator;

/**
 * Чтение, правка и удаление тарифов: доступ — чтением со скоупом, запись — по id.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TariffService implements TariffServiceInterface
{
    public function __construct(
        private readonly TariffRepositoryInterface $repository,
    ) {
    }

    /**
     * @throws TariffNotFoundException
     */
    public function getById(int $id, ?array $partnerIds): Tariff
    {
        $tariff = $this->repository->getById($id, $partnerIds);
        if ($tariff === null) {
            throw new TariffNotFoundException();
        }

        return $tariff;
    }

    public function paginate(TariffSearchDto $search): TariffPageDto
    {
        return $this->repository->paginate($search);
    }

    /**
     * @throws ValidationException
     * @throws TariffNotFoundException
     */
    public function update(int $id, ?array $partnerIds, TariffPatchDto $patch): Tariff
    {
        $fields = TariffValidator::validatePatch($patch);
        if ($fields !== []) {
            throw new ValidationException($fields);
        }

        $tariff = $this->repository->getById($id, $partnerIds);
        if ($tariff === null) {
            throw new TariffNotFoundException();
        }

        if (! $this->repository->update($id, $patch)) {
            throw new TariffNotFoundException();
        }

        // Ответ — по перечитанной записи: так в нём то, что сохранила БД
        $updated = $this->repository->getById($id, $partnerIds);
        if ($updated === null) {
            throw new TariffNotFoundException();
        }

        return $updated;
    }

    /**
     * @throws TariffNotFoundException
     */
    public function delete(int $id, ?array $partnerIds): void
    {
        $tariff = $this->repository->getById($id, $partnerIds);
        if ($tariff === null) {
            throw new TariffNotFoundException();
        }

        // false — удалён параллельно между чтением и записью
        if (! $this->repository->delete($id)) {
            throw new TariffNotFoundException();
        }
    }
}
