<?php

declare(strict_types=1);

namespace Tests\Integration;

use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use RuntimeException;

/**
 * Отказ от БД без тестовой метки: итоговое имя (database в query перекрывает путь) — отдельным словом test, не подстрокой;
 * без имени или с dbname — отказ. БД не нужна.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TestDatabaseGuardTest extends TestCase
{
    /**
     * @return array<string, array{string}>
     */
    public static function markedDatabases(): array
    {
        return [
            'суффикс' => ['pgsql://u:p@db:5432/tariff_test'],
            'префикс' => ['pgsql://u:p@db:5432/test_tariff'],
            'database в query — тоже тестовая' => ['pgsql://u:p@db:5432/x?database=tariff_test'],
            'регистр и дефис' => ['postgres://u:p@db/Tariff-TEST?sslmode=disable'],
        ];
    }

    #[DataProvider('markedDatabases')]
    public function test_database_with_test_word_is_accepted(string $url): void
    {
        $this->expectNotToPerformAssertions();

        TestDatabaseGuard::requireTestDatabase($url);
    }

    /**
     * @return array<string, array{string}>
     */
    public static function otherDatabases(): array
    {
        return [
            'рабочая' => ['pgsql://u:p@db:5432/tariff'],
            'подстрока' => ['pgsql://u:p@db:5432/contest'],
            'testing — другое слово' => ['pgsql://u:p@db:5432/tariff_testing'],
            'без имени' => ['pgsql://u:p@db:5432'],
            'database в query перекрывает путь' => ['pgsql://u:p@db:5432/tariff_test?database=prod'],
            'dbname в query' => ['pgsql://u:p@db:5432/tariff_test?dbname=prod'],
        ];
    }

    #[DataProvider('otherDatabases')]
    public function test_database_without_test_word_is_refused(string $url): void
    {
        $this->expectException(RuntimeException::class);

        TestDatabaseGuard::requireTestDatabase($url);
    }
}
