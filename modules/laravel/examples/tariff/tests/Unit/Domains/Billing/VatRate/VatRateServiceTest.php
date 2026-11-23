<?php

declare(strict_types=1);

namespace Tests\Unit\Domains\Billing\VatRate;

use App\Core\Exceptions\ValidationException;
use App\Domains\Billing\VatRate\DTO\NewVatRateDto;
use App\Domains\Billing\VatRate\Entities\VatRate;
use App\Domains\Billing\VatRate\Exceptions\VatRateNotFoundException;
use App\Domains\Billing\VatRate\Services\VatRateService;
use PHPUnit\Framework\TestCase;
use Tests\Fakes\InMemoryVatRateRepository;

/**
 * Чтение по id и создание: нет записи — 404, нарушены значения — 422 без записи.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class VatRateServiceTest extends TestCase
{
    public function test_get_by_id_returns_stored(): void
    {
        $repository = new InMemoryVatRateRepository();
        $repository->add(new VatRate(id: 1, name: 'Стандартная', percent: 12));

        self::assertSame(12, (new VatRateService($repository))->getById(1)->percent);
    }

    public function test_missing_is_not_found(): void
    {
        $this->expectException(VatRateNotFoundException::class);

        (new VatRateService(new InMemoryVatRateRepository()))->getById(1);
    }

    public function test_create_stores_new(): void
    {
        $repository = new InMemoryVatRateRepository();

        $created = (new VatRateService($repository))->create(new NewVatRateDto('Нулевая', 0));

        self::assertSame(1, $created->id);
        self::assertSame(['create'], $repository->calls);
    }

    public function test_invalid_is_rejected_without_write(): void
    {
        $repository = new InMemoryVatRateRepository();

        try {
            (new VatRateService($repository))->create(new NewVatRateDto(' ', 12));
            self::fail('invalid vat rate must be rejected');
        } catch (ValidationException $e) {
            self::assertArrayHasKey('name', $e->fields);
            self::assertSame([], $repository->calls);
        }
    }
}
