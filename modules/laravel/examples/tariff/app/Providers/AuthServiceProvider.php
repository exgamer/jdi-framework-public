<?php

declare(strict_types=1);

namespace App\Providers;

use App\Domains\Identity\Admin\Exceptions\InvalidTokenException;
use App\Domains\Identity\Admin\Exceptions\UnauthorizedException;
use App\Domains\Identity\Admin\Services\AdminAuthServiceInterface;
use App\Entrypoints\Admin\Enums\AdminPermissionEnum;
use App\Entrypoints\Admin\Http\Auth\AdminUser;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Auth;
use Illuminate\Support\Facades\Gate;
use Illuminate\Support\ServiceProvider;

/**
 * Guard admin (драйвер admin-jwt: Bearer JWT → администратор) и права админки как Gate для `can:` на маршрутах.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class AuthServiceProvider extends ServiceProvider
{
    public const ADMIN_GUARD_DRIVER = 'admin-jwt';

    public function boot(): void
    {
        // Токен не принят — 401 без причины; сбой хранилища — 500
        Auth::viaRequest(self::ADMIN_GUARD_DRIVER, function (Request $request): ?AdminUser {
            $token = $request->bearerToken();
            if ($token === null || $token === '') {
                return null;
            }

            try {
                $admin = $this->app->make(AdminAuthServiceInterface::class)->authenticate($token);
            } catch (InvalidTokenException|UnauthorizedException) {
                return null;
            }

            return new AdminUser($admin);
        });

        foreach (AdminPermissionEnum::cases() as $permission) {
            Gate::define($permission->value, static fn (AdminUser $user): bool => $user->admin->hasPermission($permission->value));
        }
    }
}
