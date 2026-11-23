<?php

declare(strict_types=1);

namespace Tests\Feature\Admin;

use App\Domains\Identity\Admin\Entities\Admin;
use App\Entrypoints\Admin\Enums\AdminPermissionEnum;
use DateTimeImmutable;
use PHPUnit\Framework\Attributes\DataProvider;
use Tests\Feature\FeatureTestCase;
use Tests\Support\Fixtures;
use Tests\Support\JwtTokens;

/**
 * guard admin и Gate на маршрутах: токен не принят — 401 без причины, нет права — 403.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class AuthTest extends FeatureTestCase
{
    public function test_request_without_token_is_401_json_without_redirect(): void
    {
        $this->get('/admin/v1/tariffs')
            ->assertUnauthorized()
            ->assertExactJson(['error' => ['code' => 'unauthorized', 'message' => 'требуется авторизация']]);
    }

    /**
     * @return array<string, array{string}>
     */
    public static function rejectedTokens(): array
    {
        return [
            'other key' => [JwtTokens::admin(7, [], 'jwt_other.key')],
            'hs256' => [JwtTokens::hs256WithPublicKey(7)],
            'other guard' => [JwtTokens::admin(7, ['guardName' => 'api'])],
            'unknown admin' => [JwtTokens::admin(99)],
            'revoked admin' => [JwtTokens::admin(8)],
        ];
    }

    #[DataProvider('rejectedTokens')]
    public function test_rejected_token_is_401(string $token): void
    {
        $this->admins->add(Fixtures::admin(7, [AdminPermissionEnum::TARIFFS_VIEW->value], [3]));
        $this->admins->add(new Admin(8, [], new DateTimeImmutable(), [AdminPermissionEnum::TARIFFS_VIEW->value], [3]));

        $this->getJson('/admin/v1/tariffs', ['Authorization' => "Bearer {$token}"])->assertUnauthorized();
    }

    public function test_scheme_is_case_insensitive(): void
    {
        $this->admins->add(Fixtures::admin(7, [AdminPermissionEnum::TARIFFS_VIEW->value], [3]));

        $this->getJson('/admin/v1/tariffs', ['Authorization' => 'bearer ' . JwtTokens::admin(7)])->assertOk();
    }

    public function test_missing_permission_is_403(): void
    {
        $headers = $this->authHeaders(Fixtures::admin(7, [AdminPermissionEnum::TARIFFS_VIEW->value], [3]));

        $this->postJson('/admin/v1/tariffs/1/deactivate', [], $headers)
            ->assertForbidden()
            ->assertJsonPath('error.message', 'недостаточно прав');
    }
}
