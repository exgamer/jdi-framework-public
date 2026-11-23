<?php

declare(strict_types=1);

namespace Tests\Unit\Domains\Billing\VatRate;

use App\Domains\Billing\VatRate\DTO\NewVatRateDto;
use App\Domains\Billing\VatRate\Validators\VatRateValidator;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

/**
 * Значения новой ставки НДС: ошибка — по полю, без исключения.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class VatRateValidatorTest extends TestCase
{
    public function test_valid_has_no_errors(): void
    {
        self::assertSame([], VatRateValidator::validateNew(new NewVatRateDto('Стандартная', VatRateValidator::MAX_PERCENT)));
    }

    /**
     * @return array<string, array{NewVatRateDto, string}>
     */
    public static function invalid(): array
    {
        return [
            'blank name' => [new NewVatRateDto('  ', 12), 'name'],
            'negative percent' => [new NewVatRateDto('Стандартная', -1), 'percent'],
            'percent over max' => [new NewVatRateDto('Стандартная', VatRateValidator::MAX_PERCENT + 1), 'percent'],
        ];
    }

    #[DataProvider('invalid')]
    public function test_invalid_reports_field(NewVatRateDto $dto, string $field): void
    {
        self::assertArrayHasKey($field, VatRateValidator::validateNew($dto));
    }
}
