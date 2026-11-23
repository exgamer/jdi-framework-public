<?php

declare(strict_types=1);

namespace Tests\Unit\Domains\Billing\Tariff;

use App\Core\Database\TransactionManagerInterface;
use App\Domains\Billing\Tariff\Commands\SetDefaultTariffCommand;
use App\Domains\Billing\Tariff\Exceptions\TariffInactiveException;
use App\Domains\Billing\Tariff\Exceptions\TariffNotFoundException;
use App\Domains\Billing\Tariff\Exceptions\TariffStateChangedException;
use PHPUnit\Framework\TestCase;
use Tests\Fakes\FakeTransactionManager;
use Tests\Fakes\InMemoryTariffRepository;
use Tests\Support\Fixtures;

/**
 * Тариф по умолчанию у партнёра один: флаг переезжает с прежнего одной транзакцией, проверки — до неё.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class SetDefaultTariffCommandTest extends TestCase
{
    private InMemoryTariffRepository $repository;

    private FakeTransactionManager $transactions;

    protected function setUp(): void
    {
        $this->repository = new InMemoryTariffRepository();
        $this->transactions = new FakeTransactionManager();
    }

    public function test_flag_moves_from_previous_default_in_one_transaction(): void
    {
        $this->repository->add(Fixtures::defaultTariff(1, 3));
        $this->repository->add(Fixtures::activeTariff(2, 3));

        $tariff = $this->command()->execute(2, [3]);

        self::assertTrue($tariff->isDefault());
        self::assertFalse($this->repository->find(1)?->isDefault());
        self::assertTrue($this->repository->find(2)?->isDefault());
        self::assertSame(1, $this->transactions->runs);
        self::assertSame(['getById:2', 'getDefaultByPartnerId:3', 'unsetDefault:1', 'makeDefault:2'], $this->repository->calls);
    }

    public function test_already_default_is_returned_without_writes(): void
    {
        $this->repository->add(Fixtures::defaultTariff(1, 3));

        $tariff = $this->command()->execute(1, null);

        self::assertTrue($tariff->isDefault());
        self::assertSame(0, $this->transactions->runs);
    }

    public function test_inactive_tariff_is_rejected_before_transaction(): void
    {
        $this->repository->add(Fixtures::inactiveTariff(1, 3));

        $this->expectException(TariffInactiveException::class);

        try {
            $this->command()->execute(1, null);
        } finally {
            self::assertSame(0, $this->transactions->runs);
        }
    }

    public function test_foreign_tariff_is_not_found(): void
    {
        $this->repository->add(Fixtures::activeTariff(1, 3));

        $this->expectException(TariffNotFoundException::class);

        $this->command()->execute(1, [4]);
    }

    public function test_parallel_change_is_state_changed(): void
    {
        // Параллельный запрос отключил тариф между чтением и записью: условный UPDATE не находит строку
        $this->repository->add(Fixtures::activeTariff(1, 3));
        $transactions = new class ($this->repository) implements TransactionManagerInterface {
            public function __construct(private readonly InMemoryTariffRepository $repository)
            {
            }

            public function run(callable $callback): mixed
            {
                $this->repository->deactivate(1);

                return $callback();
            }
        };
        $command = new SetDefaultTariffCommand($this->repository, $transactions);

        $this->expectException(TariffStateChangedException::class);

        $command->execute(1, null);
    }

    private function command(): SetDefaultTariffCommand
    {
        return new SetDefaultTariffCommand($this->repository, $this->transactions);
    }
}
