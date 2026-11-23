<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\Commands;

use App\Domains\Billing\Tariff\Entities\Tariff;
use App\Domains\Billing\Tariff\Exceptions\TariffInactiveException;
use App\Domains\Billing\Tariff\Exceptions\TariffNotFoundException;
use App\Domains\Billing\Tariff\Exceptions\TariffStateChangedException;
use App\Domains\Billing\Tariff\Repositories\TariffRepositoryInterface;

/**
 * Переход «отключён»: тариф больше не применяется к новым стоянкам. Один условный UPDATE — без транзакции.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class DeactivateTariffCommand
{
    public function __construct(
        private readonly TariffRepositoryInterface $repository,
    ) {
    }

    /**
     * @param ?list<int> $partnerIds null — без ограничения
     *
     * @throws TariffNotFoundException нет или чужой
     * @throws TariffInactiveException уже отключён
     * @throws TariffStateChangedException отключён параллельно
     */
    public function execute(int $id, ?array $partnerIds): Tariff
    {
        $tariff = $this->repository->getById($id, $partnerIds);
        if ($tariff === null) {
            throw new TariffNotFoundException();
        }

        $tariff->deactivate();

        if (! $this->repository->deactivate($id)) {
            throw new TariffStateChangedException();
        }

        return $tariff;
    }
}
