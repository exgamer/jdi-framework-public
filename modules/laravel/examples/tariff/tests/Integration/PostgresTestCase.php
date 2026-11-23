<?php

declare(strict_types=1);

namespace Tests\Integration;

use Illuminate\Support\Facades\DB;
use PHPUnit\Framework\Attributes\Group;
use Tests\TestCase;

/**
 * Репозитории на настоящем Postgres: отдельная пустая БД из TEST_DATABASE_URL с меткой test в имени (TestDatabaseGuard,
 * не общая БД разработки) — миграции один раз за прогон, таблицы очищаются перед каждым тестом. Без TEST_DATABASE_URL
 * тесты пропускаются с причиной: обычный прогон БД не требует; группа integration — отдельный запуск (--group integration).
 *
 * @author Имя Фамилия <name@example.com>
 */
#[Group('integration')]
abstract class PostgresTestCase extends TestCase
{
    private static bool $migrated = false;

    protected function setUp(): void
    {
        $url = getenv('TEST_DATABASE_URL');
        if (! is_string($url) || $url === '') {
            $this->markTestSkipped('нет TEST_DATABASE_URL — интеграционные тесты идут на отдельной пустой БД');
        }

        TestDatabaseGuard::requireTestDatabase($url);

        parent::setUp();

        config(['database.connections.pgsql.url' => $url]);
        // Соединение, открытое до смены адреса, иначе ушло бы в DB_DATABASE
        DB::purge('pgsql');
        if (! self::$migrated) {
            $this->artisan('migrate', ['--force' => true])->assertSuccessful();
            self::$migrated = true;
        }

        DB::statement('TRUNCATE billing.tariffs, identity.admin_partners, identity.admin_permissions, identity.admins, identity.partners RESTART IDENTITY CASCADE');
    }
}
