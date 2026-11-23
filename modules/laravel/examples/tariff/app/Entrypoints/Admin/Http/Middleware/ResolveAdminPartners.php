<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Http\Middleware;

use App\Core\Exceptions\ServerConfigurationException;
use App\Entrypoints\Admin\Enums\RequestAttributeEnum;
use App\Entrypoints\Admin\Http\Auth\AdminUser;
use Closure;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;
use Symfony\Component\HttpKernel\Exception\AccessDeniedHttpException;

/**
 * Партнёры администратора в атрибуты запроса (алиас resolve.admin.partners, после auth:admin): super-admin — null;
 * partner_id из query или тела не из доступных — 403 до контроллера.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class ResolveAdminPartners
{
    /**
     * @param Closure(Request): Response $next
     *
     * @throws ServerConfigurationException маршрут без auth:admin
     * @throws AccessDeniedHttpException
     */
    public function handle(Request $request, Closure $next): Response
    {
        $user = $request->user(AdminUser::GUARD);
        if (! $user instanceof AdminUser) {
            throw new ServerConfigurationException('resolve.admin.partners: no admin on the request, auth:admin is missing on the route');
        }

        $partnerIds = $user->admin->isSuperAdmin() ? null : $user->admin->partnerIds;

        // То же значение и тот же разбор, что у правила integer FormRequest: middleware и validated() видят один partner_id
        $requested = filter_var($request->input('partner_id'), FILTER_VALIDATE_INT);
        if ($partnerIds !== null && $requested !== false && ! in_array($requested, $partnerIds, true)) {
            throw new AccessDeniedHttpException('partner is out of admin scope');
        }

        $request->attributes->set(RequestAttributeEnum::PARTNER_IDS->value, $partnerIds);

        return $next($request);
    }
}
