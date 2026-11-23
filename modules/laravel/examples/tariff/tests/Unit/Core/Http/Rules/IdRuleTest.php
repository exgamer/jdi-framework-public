<?php

declare(strict_types=1);

namespace Tests\Unit\Core\Http\Rules;

use App\Core\Http\Rules\IdRule;
use Illuminate\Contracts\Validation\ValidationRule;
use Illuminate\Support\Facades\Validator;
use PHPUnit\Framework\Attributes\DataProvider;
use Tests\TestCase;

/**
 * Граница id рядом с `integer`: нецелое — одна ошибка типа, не две; целое ниже границы — ошибка правила; верха нет.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class IdRuleTest extends TestCase
{
    /**
     * @return array<string, array{mixed}>
     */
    public static function notIntegers(): array
    {
        return [
            'не число' => ['abc'],
            'дробное' => ['1.5'],
            'отрицательное дробное' => ['-1.5'],
            'больше bigint' => ['9223372036854775808'],
        ];
    }

    #[DataProvider('notIntegers')]
    public function test_not_integer_gives_only_type_error(mixed $id): void
    {
        $errors = $this->errors($id, IdRule::positive());

        self::assertSame(['id должен быть целым числом'], $errors);
    }

    public function test_positive_rejects_zero_and_negative(): void
    {
        self::assertSame(['id должен быть не меньше 1'], $this->errors('0', IdRule::positive()));
        self::assertSame(['id должен быть не меньше 1'], $this->errors(-1, IdRule::positive()));
        self::assertSame([], $this->errors('9223372036854775807', IdRule::positive()));
    }

    public function test_non_negative_accepts_zero(): void
    {
        self::assertSame([], $this->errors('0', IdRule::nonNegative()));
        self::assertSame(['id должен быть не меньше 0'], $this->errors('-1', IdRule::nonNegative()));
    }

    /**
     * @return list<string>
     */
    private function errors(mixed $id, ValidationRule $rule): array
    {
        return Validator::make(['id' => $id], ['id' => ['integer', $rule]])->errors()->get('id');
    }
}
