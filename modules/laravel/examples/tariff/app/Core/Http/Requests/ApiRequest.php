<?php

declare(strict_types=1);

namespace App\Core\Http\Requests;

use App\Core\Http\Rules\IdRule;
use Illuminate\Contracts\Validation\ValidationRule;
use Illuminate\Foundation\Http\FormRequest;

/**
 * Базовый FormRequest API: только формат входа; права — `can:` маршрута.
 *
 * @author Имя Фамилия <name@example.com>
 */
abstract class ApiRequest extends FormRequest
{
    public function authorize(): bool
    {
        return true;
    }

    /**
     * Формат id записи: целое (больше bigint — не целое) больше 0; на нецелом — одна ошибка, а не две.
     *
     * @return list<string|ValidationRule>
     */
    public static function idRules(): array
    {
        return ['integer', IdRule::positive()];
    }
}
