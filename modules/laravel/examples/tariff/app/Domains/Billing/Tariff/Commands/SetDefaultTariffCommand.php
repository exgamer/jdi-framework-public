<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\Commands;

use App\Core\Database\TransactionManagerInterface;
use App\Domains\Billing\Tariff\Entities\Tariff;
use App\Domains\Billing\Tariff\Exceptions\TariffInactiveException;
use App\Domains\Billing\Tariff\Exceptions\TariffNotFoundException;
use App\Domains\Billing\Tariff\Exceptions\TariffStateChangedException;
use App\Domains\Billing\Tariff\Repositories\TariffRepositoryInterface;
use Throwable;

/**
 * Переход «тариф по умолчанию»: флаг переезжает с прежнего тарифа партнёра на этот — у партнёра он один.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class SetDefaultTariffCommand
{
    public function __construct(
        private readonly TariffRepositoryInterface $repository,
        private readonly TransactionManagerInterface $transactionManager,
    ) {
    }

    /**
     * Уже по умолчанию — тариф без записи. Снять флаг прежнего и поставить этому — одной транзакцией; от параллельной
     * смены защищают условие UPDATE и уникальный индекс: отказ записи — 422, транзакция откатывается.
     *
     * @param ?list<int> $partnerIds null — без ограничения
     *
     * @throws TariffNotFoundException нет или чужой
     * @throws TariffInactiveException отключён
     * @throws TariffStateChangedException параллельная смена
     * @throws Throwable
     */
    public function execute(int $id, ?array $partnerIds): Tariff
    {
        $tariff = $this->repository->getById($id, $partnerIds);
        if ($tariff === null) {
            throw new TariffNotFoundException();
        }

        $wasDefault = $tariff->isDefault();
        $tariff->makeDefault();
        if ($wasDefault) {
            return $tariff;
        }

        $previous = $this->repository->getDefaultByPartnerId($tariff->partnerId);

        $this->transactionManager->run(function () use ($previous, $id): void {
            // Прежний снят или отключён параллельно — флаг уже свободен, это не ошибка
            if ($previous?->id !== null) {
                $this->repository->unsetDefault($previous->id);
            }

            if (! $this->repository->makeDefault($id)) {
                throw new TariffStateChangedException();
            }
        });

        return $tariff;
    }
}
