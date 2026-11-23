<?php

declare(strict_types=1);

namespace App\Infrastructure\Postgres\Database;

use App\Core\Health\ReadinessProbeInterface;
use Illuminate\Database\QueryException;
use Illuminate\Support\Facades\DB;

/**
 * Readiness: соединение с БД по умолчанию отвечает на запрос (таймаут — statement_timeout подключения).
 *
 * @author Имя Фамилия <name@example.com>
 */
final class DatabaseReadinessProbe implements ReadinessProbeInterface
{
    public function name(): string
    {
        return 'database';
    }

    /**
     * @throws QueryException
     */
    public function check(): void
    {
        DB::select('SELECT 1');
    }
}
