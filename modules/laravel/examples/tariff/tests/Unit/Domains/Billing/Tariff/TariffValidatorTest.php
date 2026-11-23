<?php

declare(strict_types=1);

namespace Tests\Unit\Domains\Billing\Tariff;

use App\Common\Enums\CurrencyEnum;
use App\Domains\Billing\Tariff\DTO\NewTariffDto;
use App\Domains\Billing\Tariff\DTO\TariffPatchDto;
use App\Domains\Billing\Tariff\Validators\TariffValidator;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;
use Tests\Support\Fixtures;

/**
 * Значения входа тарифа: ошибка — по полю, без исключения.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TariffValidatorTest extends TestCase
{
    public function test_valid_new_tariff_has_no_errors(): void
    {
        self::assertSame([], TariffValidator::validateNew(Fixtures::newTariff(3)));
    }

    /**
     * @return array<string, array{NewTariffDto, string}>
     */
    public static function invalidNewTariffs(): array
    {
        return [
            'blank name' => [new NewTariffDto(3, '  ', CurrencyEnum::KZT, 0, 500), 'name'],
            'zero price' => [new NewTariffDto(3, 'Стандарт', CurrencyEnum::KZT, 0, 0), 'price'],
            'negative grace' => [new NewTariffDto(3, 'Стандарт', CurrencyEnum::KZT, -1, 500), 'grace_minutes'],
            'grace over a day' => [new NewTariffDto(3, 'Стандарт', CurrencyEnum::KZT, TariffValidator::MAX_GRACE_MINUTES + 1, 500), 'grace_minutes'],
        ];
    }

    #[DataProvider('invalidNewTariffs')]
    public function test_invalid_new_tariff_reports_field(NewTariffDto $dto, string $field): void
    {
        self::assertArrayHasKey($field, TariffValidator::validateNew($dto));
    }

    public function test_patch_checks_only_passed_fields(): void
    {
        self::assertSame([], TariffValidator::validatePatch(new TariffPatchDto(null, null)));
        self::assertArrayHasKey('name', TariffValidator::validatePatch(new TariffPatchDto('', null)));
        self::assertArrayHasKey('grace_minutes', TariffValidator::validatePatch(new TariffPatchDto(null, 1441)));
    }
}
