<?php

declare(strict_types=1);

namespace App\Providers;

use App\Core\BuildInfo;
use App\Core\Database\TransactionManagerInterface;
use App\Core\Exceptions\ServerConfigurationException;
use App\Entrypoints\System\ApiDocs\Http\Controllers\ApiDocsController;
use App\Entrypoints\System\Health\Http\Controllers\HealthController;
use App\Infrastructure\Postgres\Database\DatabaseReadinessProbe;
use App\Infrastructure\Postgres\Database\DatabaseTransactionManager;
use Illuminate\Contracts\Config\Repository;
use Illuminate\Contracts\Foundation\Application;
use Illuminate\Support\ServiceProvider;

/**
 * Сборка технической механики: транзакции, версия сборки, пробы readiness, схема API.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class AppServiceProvider extends ServiceProvider
{
    public function register(): void
    {
        $this->app->bind(TransactionManagerInterface::class, DatabaseTransactionManager::class);

        $this->app->singleton(BuildInfo::class, static function (Application $app): BuildInfo {
            $config = $app->make(Repository::class);

            return new BuildInfo((string) $config->get('app.version'), (string) $config->get('app.commit'));
        });

        $this->app->when(HealthController::class)
            ->needs('$probes')
            ->give(static fn (Application $app): array => [$app->make(DatabaseReadinessProbe::class)]);

        $this->app->when(ApiDocsController::class)
            ->needs('$schema')
            ->give(static function (Application $app): array {
                $content = (string) file_get_contents($app->basePath('api/openapi.json'));
                $schema = json_decode($content, true);

                return is_array($schema) ? $schema : throw new ServerConfigurationException('api/openapi.json is not a JSON object');
            });
    }
}
