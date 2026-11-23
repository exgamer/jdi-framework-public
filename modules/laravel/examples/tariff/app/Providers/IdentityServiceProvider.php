<?php

declare(strict_types=1);

namespace App\Providers;

use App\Core\Config\RequiredConfig;
use App\Core\Exceptions\ServerConfigurationException;
use App\Domains\Identity\Admin\Repositories\AdminRepositoryInterface;
use App\Domains\Identity\Admin\Repositories\TokenVerifierInterface;
use App\Domains\Identity\Admin\Services\AdminAuthService;
use App\Domains\Identity\Admin\Services\AdminAuthServiceInterface;
use App\Domains\Identity\Partner\Repositories\PartnerRepositoryInterface;
use App\Infrastructure\Jwt\Identity\Admin\JwtTokenVerifier;
use App\Infrastructure\Postgres\Identity\Admin\Repositories\AdminRepository;
use App\Infrastructure\Postgres\Identity\Partner\Repositories\PartnerRepository;
use Illuminate\Contracts\Foundation\Application;
use Illuminate\Support\ServiceProvider;

/**
 * Сборка домена identity: администраторы и партнёры, проверка JWT сервиса авторизации.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class IdentityServiceProvider extends ServiceProvider
{
    public function register(): void
    {
        $this->app->bind(AdminRepositoryInterface::class, AdminRepository::class);
        $this->app->bind(PartnerRepositoryInterface::class, PartnerRepository::class);
        $this->app->bind(AdminAuthServiceInterface::class, AdminAuthService::class);

        $this->app->singleton(TokenVerifierInterface::class, static function (Application $app): JwtTokenVerifier {
            $config = $app->make(RequiredConfig::class);
            $publicKeyBase64 = $config->string('auth.admin_jwt.public_key_base64');
            $leewaySeconds = $config->nonNegativeInt('auth.admin_jwt.leeway_seconds');
            $config->throwIfInvalid();

            $publicKey = base64_decode($publicKeyBase64, true);
            if ($publicKey === false || openssl_pkey_get_public($publicKey) === false) {
                throw new ServerConfigurationException('invalid configuration: auth.admin_jwt.public_key_base64: base64 of a PEM public key expected');
            }

            return new JwtTokenVerifier($publicKey, $leewaySeconds);
        });

        $this->app->when(AdminAuthService::class)
            ->needs('$guardName')
            ->give(static function (Application $app): string {
                $config = $app->make(RequiredConfig::class);
                $guardName = $config->string('auth.admin_jwt.guard_name');
                $config->throwIfInvalid();

                return $guardName;
            });
    }
}
