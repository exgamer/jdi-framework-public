<?php

declare(strict_types=1);

namespace Tests\Fakes;

use App\Core\Database\TransactionManagerInterface;

/**
 * Транзакция без БД: замыкание выполняется сразу, счётчик — сколько транзакций открыто.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class FakeTransactionManager implements TransactionManagerInterface
{
    public int $runs = 0;

    public function run(callable $callback): mixed
    {
        $this->runs++;

        return $callback();
    }
}
