<?php

declare(strict_types=1);

namespace App\Core\Http\Requests;

/**
 * FormRequest маршрута с `{id}` в пути: id проверяется в rules() вместе с телом — не число, ≤ 0 или больше bigint — 422 одной ошибкой,
 * а не 404 маршрутизатора (ограничения `whereNumber` на маршруте нет).
 *
 * @author Имя Фамилия <name@example.com>
 */
abstract class RouteIdRequest extends ApiRequest
{
    /**
     * Правила тела маршрута, без id.
     *
     * @return array<string, mixed>
     */
    abstract protected function bodyRules(): array;

    /**
     * @return array<string, mixed>
     */
    public function rules(): array
    {
        return ['id' => ['required', ...self::idRules()]] + $this->bodyRules();
    }

    public function id(): int
    {
        return (int) $this->validated('id');
    }

    /**
     * id пути — в данные проверки поверх одноимённого поля тела.
     */
    protected function prepareForValidation(): void
    {
        $this->merge(['id' => $this->route('id')]);
    }
}
