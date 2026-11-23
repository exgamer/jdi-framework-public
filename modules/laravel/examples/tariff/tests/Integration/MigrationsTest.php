<?php

declare(strict_types=1);

namespace Tests\Integration;

use Illuminate\Support\Facades\Schema;

/**
 * У каждой миграции есть down: откат всех и повторное применение проходят на пустой БД.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class MigrationsTest extends PostgresTestCase
{
    public function test_rollback_and_reapply(): void
    {
        $this->artisan('migrate:reset', ['--force' => true])->assertSuccessful();
        self::assertFalse(Schema::hasTable('billing.tariffs'));

        $this->artisan('migrate', ['--force' => true])->assertSuccessful();
        self::assertTrue(Schema::hasTable('billing.tariffs'));
    }
}
