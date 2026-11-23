<?php

declare(strict_types=1);

namespace App\Core\Database;

use Throwable;

/**
 * Транзакция на соединении БД репозиториев: исключение в замыкании — откат и проброс.
 *
 * @author Имя Фамилия <name@example.com>
 */
interface TransactionManagerInterface
{
    /**
     * @template TReturn
     *
     * @param callable(): TReturn $callback
     *
     * @return TReturn
     *
     * @throws Throwable
     */
    public function run(callable $callback): mixed;
}
