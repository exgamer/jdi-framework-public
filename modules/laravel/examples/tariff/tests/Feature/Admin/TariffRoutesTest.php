<?php

declare(strict_types=1);

namespace Tests\Feature\Admin;

use App\Common\Enums\CurrencyEnum;
use App\Domains\Identity\Partner\Entities\Partner;
use App\Entrypoints\Admin\Enums\AdminPermissionEnum;
use Closure;
use GuzzleHttp\Exception\ConnectException;
use GuzzleHttp\Exception\ConnectTimeoutException;
use GuzzleHttp\Promise\Create;
use Illuminate\Http\Client\Request;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Sleep;
use PHPUnit\Framework\Attributes\DataProvider;
use Tests\Feature\FeatureTestCase;
use Tests\Support\Fixtures;

/**
 * Админка тарифов: скоуп партнёров, коды ответов, формат ответа и переходы.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TariffRoutesTest extends FeatureTestCase
{
    private const ALL = [AdminPermissionEnum::TARIFFS_VIEW->value, AdminPermissionEnum::TARIFFS_CREATE->value, AdminPermissionEnum::TARIFFS_UPDATE->value];

    protected function setUp(): void
    {
        parent::setUp();

        Sleep::fake();
        $this->partners->add(Fixtures::partner(3));
        $this->partners->add(Fixtures::partner(4));
        $this->tariffs->add(Fixtures::activeTariff(1, 3));
        $this->tariffs->add(Fixtures::activeTariff(2, 4));
        $this->tariffs->add(Fixtures::defaultTariff(3, 3));
    }

    public function test_index_returns_only_admin_partners_newest_first(): void
    {
        $response = $this->getJson('/admin/v1/tariffs?per_page=1', $this->authHeaders(Fixtures::admin(7, self::ALL, [3])));

        $response->assertOk()
            ->assertExactJson([
                'data' => [['id' => 3, 'partner_id' => 3, 'name' => 'Тариф 3', 'currency' => 'KZT', 'grace_minutes' => 15, 'price' => 500, 'is_default' => true, 'is_active' => true]],
                'meta' => ['page' => 1, 'per_page' => 1, 'total' => 2],
            ]);
    }

    public function test_index_with_foreign_partner_id_is_forbidden(): void
    {
        $this->getJson('/admin/v1/tariffs?partner_id=4', $this->authHeaders(Fixtures::admin(7, self::ALL, [3])))
            ->assertForbidden()
            ->assertJsonPath('error.code', 'forbidden');
    }

    public function test_admin_without_partners_sees_empty_list(): void
    {
        $this->getJson('/admin/v1/tariffs', $this->authHeaders(Fixtures::admin(7, self::ALL, [])))
            ->assertOk()
            ->assertJsonPath('data', [])
            ->assertJsonPath('meta.total', 0);
    }

    public function test_super_admin_sees_all_partners(): void
    {
        $this->getJson('/admin/v1/tariffs', $this->authHeaders(Fixtures::superAdmin(1)))
            ->assertOk()
            ->assertJsonPath('meta.total', 3);
    }

    /**
     * @return array<string, array{string}>
     */
    public static function invalidIds(): array
    {
        return ['not a number' => ['abc'], 'zero' => ['0'], 'negative' => ['-1'], 'over bigint' => ['9223372036854775808']];
    }

    #[DataProvider('invalidIds')]
    public function test_invalid_path_id_is_422(string $id): void
    {
        $this->getJson("/admin/v1/tariffs/{$id}", $this->authHeaders(Fixtures::admin(7, self::ALL, [3])))
            ->assertUnprocessable()
            ->assertJsonStructure(['error' => ['code', 'message', 'fields' => ['id']]]);
    }

    public function test_foreign_tariff_is_404(): void
    {
        $this->getJson('/admin/v1/tariffs/2', $this->authHeaders(Fixtures::admin(7, self::ALL, [3])))
            ->assertNotFound()
            ->assertExactJson(['error' => ['code' => 'not_found', 'message' => 'тариф не найден']]);
    }

    public function test_create_returns_201_with_new_tariff(): void
    {
        Http::fake(['cityparking.test/*' => Http::response(['data' => ['partner_id' => 3, 'max_price' => 1000]])]);

        $this->postJson('/admin/v1/tariffs', $this->body(), $this->authHeaders(Fixtures::admin(7, self::ALL, [3])))
            ->assertCreated()
            ->assertJsonPath('data.id', 4)
            ->assertJsonPath('data.is_active', true)
            ->assertJsonPath('data.is_default', false);
    }

    public function test_create_for_foreign_partner_is_forbidden_before_workflow(): void
    {
        Http::fake();

        $this->postJson('/admin/v1/tariffs', $this->body(['partner_id' => 4]), $this->authHeaders(Fixtures::admin(7, self::ALL, [3])))
            ->assertForbidden();
        Http::assertNothingSent();
    }

    public function test_create_format_errors_are_422_by_field(): void
    {
        $this->postJson('/admin/v1/tariffs', ['name' => str_repeat('я', 256), 'currency' => 'EUR', 'price' => 0], $this->authHeaders(Fixtures::admin(7, self::ALL, [3])))
            ->assertUnprocessable()
            ->assertJsonStructure(['error' => ['fields' => ['partner_id', 'name', 'currency', 'grace_minutes', 'price']]]);
    }

    public function test_create_for_inactive_partner_is_422(): void
    {
        $this->partners->add(new Partner(5, false, CurrencyEnum::KZT));

        $this->postJson('/admin/v1/tariffs', $this->body(['partner_id' => 5]), $this->authHeaders(Fixtures::superAdmin(1)))
            ->assertUnprocessable()
            ->assertJsonPath('error.fields.partner_id', 'партнёр отключён');
    }

    public function test_create_above_registry_limit_is_422(): void
    {
        Http::fake(['*' => Http::response(['data' => ['partner_id' => 3, 'max_price' => 100]])]);

        $this->postJson('/admin/v1/tariffs', $this->body(), $this->authHeaders(Fixtures::admin(7, self::ALL, [3])))
            ->assertUnprocessable()
            ->assertJsonPath('error.fields.price', 'цена выше лимита партнёра (100)');
    }

    /**
     * @return array<string, array{int, Closure(Request): mixed}>
     */
    public static function registryFailures(): array
    {
        return [
            'error' => [502, static fn (Request $request) => Http::response('', 500)],
            'unavailable' => [503, static fn (Request $request) => Create::rejectionFor(new ConnectException('refused', $request->toPsrRequest()))],
            'timeout' => [504, static fn (Request $request) => Create::rejectionFor(new ConnectTimeoutException('timed out', $request->toPsrRequest()))],
        ];
    }

    /**
     * @param Closure(Request): mixed $registry
     */
    #[DataProvider('registryFailures')]
    public function test_registry_failure_is_5xx_of_upstream_kind(int $expected, Closure $registry): void
    {
        Http::fake(['*' => $registry]);

        $this->postJson('/admin/v1/tariffs', $this->body(), $this->authHeaders(Fixtures::admin(7, self::ALL, [3])))
            ->assertStatus($expected);
        self::assertNotContains('create', $this->tariffs->calls);
    }

    public function test_update_changes_passed_fields_and_ignores_state(): void
    {
        $this->patchJson('/admin/v1/tariffs/1', ['name' => 'Ночной', 'is_default' => true, 'is_active' => false], $this->authHeaders(Fixtures::admin(7, self::ALL, [3])))
            ->assertOk()
            ->assertJsonPath('data.name', 'Ночной')
            ->assertJsonPath('data.grace_minutes', 15)
            ->assertJsonPath('data.is_default', false)
            ->assertJsonPath('data.is_active', true);
    }

    public function test_update_of_foreign_tariff_is_404(): void
    {
        $this->patchJson('/admin/v1/tariffs/2', ['name' => 'Ночной'], $this->authHeaders(Fixtures::admin(7, self::ALL, [3])))
            ->assertNotFound();
        self::assertSame('Тариф 2', $this->tariffs->find(2)?->name);
    }

    public function test_set_default_moves_flag(): void
    {
        $this->postJson('/admin/v1/tariffs/1/set-default', [], $this->authHeaders(Fixtures::admin(7, self::ALL, [3])))
            ->assertOk()
            ->assertJsonPath('data.is_default', true);
        self::assertFalse($this->tariffs->find(3)?->isDefault());
    }

    public function test_deactivate_twice_is_422(): void
    {
        $headers = $this->authHeaders(Fixtures::admin(7, self::ALL, [3]));

        $this->postJson('/admin/v1/tariffs/3/deactivate', [], $headers)
            ->assertOk()
            ->assertJsonPath('data.is_active', false)
            ->assertJsonPath('data.is_default', false);
        $this->postJson('/admin/v1/tariffs/3/deactivate', [], $headers)
            ->assertUnprocessable()
            ->assertJsonPath('error.message', 'тариф отключён');
    }

    public function test_delete_responds_204_and_hides_tariff(): void
    {
        $headers = $this->authHeaders(Fixtures::admin(7, [...self::ALL, AdminPermissionEnum::TARIFFS_DELETE->value], [3]));

        $this->deleteJson('/admin/v1/tariffs/3', [], $headers)->assertNoContent();
        $this->getJson('/admin/v1/tariffs/3', $headers)->assertNotFound();
    }

    public function test_delete_of_foreign_tariff_is_404(): void
    {
        $this->deleteJson('/admin/v1/tariffs/2', [], $this->authHeaders(Fixtures::admin(7, [AdminPermissionEnum::TARIFFS_DELETE->value], [3])))
            ->assertNotFound();
        self::assertNotNull($this->tariffs->find(2));
    }

    public function test_delete_without_permission_is_403(): void
    {
        $this->deleteJson('/admin/v1/tariffs/3', [], $this->authHeaders(Fixtures::admin(7, self::ALL, [3])))
            ->assertForbidden();
        self::assertNotNull($this->tariffs->find(3));
    }

    public function test_deactivate_many_responds_204(): void
    {
        $this->postJson('/admin/v1/tariffs/deactivate', ['ids' => [1, 3]], $this->authHeaders(Fixtures::admin(7, self::ALL, [3])))
            ->assertNoContent();
        self::assertFalse($this->tariffs->find(1)?->isActive());
        self::assertFalse($this->tariffs->find(3)?->isDefault());
    }

    public function test_deactivate_many_with_foreign_tariff_is_422_without_write(): void
    {
        $this->postJson('/admin/v1/tariffs/deactivate', ['ids' => [1, 2]], $this->authHeaders(Fixtures::admin(7, self::ALL, [3])))
            ->assertUnprocessable()
            ->assertExactJson(['error' => ['code' => 'validation_failed', 'message' => 'данные не прошли проверку', 'fields' => ['ids' => 'тарифы не найдены: 2']]]);
        self::assertTrue($this->tariffs->find(1)?->isActive());
    }

    /**
     * @return array<string, array{array<string, mixed>}>
     */
    public static function invalidIdLists(): array
    {
        return ['missing' => [['id' => 1]], 'empty' => [['ids' => []]], 'duplicate' => [['ids' => [1, 1]]], 'zero' => [['ids' => [0]]], 'not a list' => [['ids' => ['a' => 1]]]];
    }

    /**
     * @param array<string, mixed> $body
     */
    #[DataProvider('invalidIdLists')]
    public function test_deactivate_many_format_errors_are_422(array $body): void
    {
        $this->postJson('/admin/v1/tariffs/deactivate', $body, $this->authHeaders(Fixtures::admin(7, self::ALL, [3])))
            ->assertUnprocessable();
        self::assertSame([], $this->tariffs->calls);
    }

    public function test_body_errors(): void
    {
        $headers = $this->authHeaders(Fixtures::admin(7, self::ALL, [3]));

        $this->call('POST', '/admin/v1/tariffs', [], [], [], $this->server($headers, 'application/json'), '{"name":')->assertStatus(400);
        $this->call('POST', '/admin/v1/tariffs', [], [], [], $this->server($headers, 'application/json'), '{} {}')->assertStatus(400);
        $this->call('POST', '/admin/v1/tariffs', [], [], [], $this->server($headers, 'application/json'), '[1]')->assertStatus(400);
        $this->call('POST', '/admin/v1/tariffs', [], [], [], $this->server($headers, 'text/plain'), 'name=x')->assertStatus(415);
        $tooLarge = '{"name":"' . str_repeat('a', 1_048_576) . '"}';
        $this->call('POST', '/admin/v1/tariffs', [], [], [], $this->server($headers, 'application/json'), $tooLarge)->assertStatus(413);
    }

    /**
     * @param array<string, mixed> $override
     *
     * @return array<string, mixed>
     */
    private function body(array $override = []): array
    {
        return [...['partner_id' => 3, 'name' => 'Стандарт', 'currency' => 'KZT', 'grace_minutes' => 15, 'price' => 500], ...$override];
    }

    /**
     * @param array<string, string> $headers
     *
     * @return array<string, string>
     */
    private function server(array $headers, string $contentType): array
    {
        return ['HTTP_AUTHORIZATION' => $headers['Authorization'], 'HTTP_ACCEPT' => 'application/json', 'CONTENT_TYPE' => $contentType];
    }
}
