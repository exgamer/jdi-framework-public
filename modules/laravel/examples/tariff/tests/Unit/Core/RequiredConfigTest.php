<?php

declare(strict_types=1);

namespace Tests\Unit\Core;

use App\Core\Config\RequiredConfig;
use App\Core\Exceptions\ServerConfigurationException;
use Illuminate\Config\Repository;
use PHPUnit\Framework\TestCase;

/**
 * Обязательные настройки: все проблемы — одной ошибкой, URL нормализуется при чтении.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class RequiredConfigTest extends TestCase
{
    public function test_url_is_normalized(): void
    {
        $config = new RequiredConfig(new Repository(['url' => ' https://registry.test/ ']));

        self::assertSame('https://registry.test', $config->url('url'));
        $config->throwIfInvalid();
    }

    public function test_all_problems_are_reported_at_once(): void
    {
        $config = new RequiredConfig(new Repository(['url' => 'registry.test', 'timeout' => '0', 'leeway' => '-1']));
        $config->url('url');
        $config->string('missing');
        $config->positiveInt('timeout');
        $config->nonNegativeInt('leeway');

        try {
            $config->throwIfInvalid();
            self::fail('invalid configuration must be rejected');
        } catch (ServerConfigurationException $e) {
            foreach (['url', 'missing', 'timeout', 'leeway'] as $key) {
                self::assertStringContainsString("{$key}:", $e->getMessage());
            }
        }
    }
}
