<?php

declare(strict_types=1);

namespace App\Core\Http\Responses;

use App\Core\Http\Pagination\Page;
use JsonSerializable;

/**
 * Страница списка для ответа: ApiResponseMiddleware отдаёт её как `{"data": [...], "meta": {page, per_page, total}}`.
 *
 * @author Имя Фамилия <name@example.com>
 */
final readonly class PaginatedResponse implements JsonSerializable
{
    /**
     * @param list<JsonSerializable> $items
     * @param int $total всего записей по фильтру, не только на странице
     */
    public function __construct(
        public array $items,
        public Page $page,
        public int $total,
    ) {
    }

    /**
     * @return array{page: int, per_page: int, total: int}
     */
    public function meta(): array
    {
        return [
            'page' => $this->page->page,
            'per_page' => $this->page->perPage,
            'total' => $this->total,
        ];
    }

    /**
     * @return list<JsonSerializable>
     */
    public function jsonSerialize(): array
    {
        return $this->items;
    }
}
