<?php

declare(strict_types=1);

namespace Tests\Integration;

use Illuminate\Support\ConfigurationUrlParser;
use InvalidArgumentException;
use RuntimeException;

/**
 * Интеграционные тесты накатывают миграции и очищают таблицы: БД из TEST_DATABASE_URL должна быть помечена как
 * тестовая — слово test в имени (tariff_test, test_tariff). Рабочую или общую БД разработки обвязка не трогает, даже
 * если адрес указан по ошибке.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TestDatabaseGuard
{
    private const TEST_MARK = 'test';

    /**
     * Имя — итоговое, как его разберёт Laravel (ConfigurationUrlParser): параметр database в query перекрывает путь
     * (`…/x_test?database=prod` подключится к prod); параметр dbname — отказ: имя должно быть одно.
     *
     * @throws RuntimeException адрес не разобран, имя БД двоякое или без слова test
     */
    public static function requireTestDatabase(string $url): void
    {
        try {
            $config = (new ConfigurationUrlParser())->parseConfiguration(['url' => $url]);
        } catch (InvalidArgumentException $e) {
            throw new RuntimeException('TEST_DATABASE_URL не разобран: ' . $e->getMessage(), 0, $e);
        }

        if (array_key_exists('dbname', $config)) {
            throw new RuntimeException('TEST_DATABASE_URL с параметром dbname: имя БД — только в пути (…/tariff_test)');
        }

        $database = $config['database'] ?? null;
        if (! is_string($database) || $database === '') {
            throw new RuntimeException('TEST_DATABASE_URL без имени БД: нужен адрес вида pgsql://user:pass@host:5432/tariff_test');
        }

        $words = preg_split('/[^a-z0-9]+/', strtolower($database), -1, PREG_SPLIT_NO_EMPTY);

        if (! in_array(self::TEST_MARK, $words === false ? [] : $words, true)) {
            throw new RuntimeException(sprintf(
                'БД «%s» не помечена как тестовая (нужно слово %s в имени: tariff_test): интеграционные тесты очищают таблицы',
                $database,
                self::TEST_MARK,
            ));
        }
    }
}
