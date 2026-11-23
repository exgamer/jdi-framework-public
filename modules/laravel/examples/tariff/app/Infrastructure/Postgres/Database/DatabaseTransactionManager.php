<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Database;

use App\Core\Database\TransactionManagerInterface;
use Illuminate\Support\Facades\DB;
use Throwable;

/**
 * Транзакция на соединении БД по умолчанию — том же, что у Eloquent-репозиториев.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class DatabaseTransactionManager implements TransactionManagerInterface
{
    /**
     * @throws Throwable
     */
    public function run(callable $callback): mixed
    {
        return DB::transaction($callback(...));
    }
}
