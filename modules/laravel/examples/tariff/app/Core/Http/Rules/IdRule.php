<?php

declare(strict_types=1);

namespace App\Core\Http\Rules;

use Closure;
use Illuminate\Contracts\Validation\ValidationRule;

/**
 * Нижняя граница id — только у целого значения: нецелое уже отклонил `integer` рядом, второй ошибки нет.
 * Верхней границы нет: её держит `integer` (больше PHP_INT_MAX, он же предел bigint, — не целое).
 *
 * @author Имя Фамилия <name@example.com>
 */
final readonly class IdRule implements ValidationRule
{
    private function __construct(
        private int $min,
    ) {
    }

    /**
     * id записи: больше 0.
     */
    public static function positive(): self
    {
        return new self(1);
    }

    /**
     * 0 значит «все» (фильтр списка) — по коду легаси, не по имени поля.
     */
    public static function nonNegative(): self
    {
        return new self(0);
    }

    public function validate(string $attribute, mixed $value, Closure $fail): void
    {
        $id = filter_var($value, FILTER_VALIDATE_INT);
        if ($id !== false && $id < $this->min) {
            $fail('validation.min.numeric')->translate(['min' => (string) $this->min]);
        }
    }
}
