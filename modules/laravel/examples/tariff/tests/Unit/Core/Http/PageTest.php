<?php

declare(strict_types=1);

namespace Tests\Unit\Core\Http;

use App\Core\Http\Pagination\Page;
use PHPUnit\Framework\TestCase;

/**
 * page 0 или не передан — первая страница до расчёта смещения; per_page 0 — умолчание.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class PageTest extends TestCase
{
    public function test_zero_and_missing_are_first_page_and_default_size(): void
    {
        foreach ([[], ['page' => 0, 'per_page' => 0]] as $validated) {
            $page = Page::fromValidated($validated);

            self::assertSame(1, $page->page);
            self::assertSame(Page::DEFAULT_PER_PAGE, $page->perPage);
        }
    }

    public function test_passed_values_are_kept(): void
    {
        $page = Page::fromValidated(['page' => '3', 'per_page' => '50']);

        self::assertSame(3, $page->page);
        self::assertSame(50, $page->perPage);
    }
}
