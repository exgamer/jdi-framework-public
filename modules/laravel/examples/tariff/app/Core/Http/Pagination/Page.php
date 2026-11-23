<?php

declare(strict_types=1);

namespace App\Core\Http\Pagination;

/**
 * Страница списка из query: `page` 0 или не передан — первая, `per_page` 0 или не передан — умолчание; пределы — в rules().
 *
 * @author Имя Фамилия <name@example.com>
 */
final readonly class Page
{
    public const MAX_PAGE = 10000;

    public const MAX_PER_PAGE = 100;

    public const DEFAULT_PER_PAGE = 20;

    private function __construct(
        public int $page,
        public int $perPage,
    ) {
    }

    /**
     * Правила формата `page` и `per_page` для FormRequest списка.
     *
     * @return array<string, list<string>>
     */
    public static function rules(): array
    {
        return [
            'page' => ['sometimes', 'integer', 'min:0', 'max:' . self::MAX_PAGE],
            'per_page' => ['sometimes', 'integer', 'min:0', 'max:' . self::MAX_PER_PAGE],
        ];
    }

    /**
     * @param array<string, mixed> $validated данные, прошедшие rules()
     */
    public static function fromValidated(array $validated): self
    {
        $page = (int) ($validated['page'] ?? 0);
        $perPage = (int) ($validated['per_page'] ?? 0);

        return new self(max($page, 1), $perPage > 0 ? $perPage : self::DEFAULT_PER_PAGE);
    }
}
