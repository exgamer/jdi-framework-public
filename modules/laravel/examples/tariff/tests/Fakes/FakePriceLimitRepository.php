<?php

declare(strict_types=1);

namespace Tests\Fakes;

use App\Domains\Billing\Tariff\Entities\PriceLimit;
use App\Domains\Billing\Tariff\Repositories\PriceLimitRepositoryInterface;
use Throwable;

/**
 * Реестр лимитов цен: заданный лимит или заданная ошибка.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class FakePriceLimitRepository implements PriceLimitRepositoryInterface
{
    /** @var list<int> */
    public array $calls = [];

    public function __construct(
        public ?PriceLimit $limit = null,
        public ?Throwable $error = null,
    ) {
    }

    public function getByPartnerId(int $partnerId): ?PriceLimit
    {
        $this->calls[] = $partnerId;
        if ($this->error !== null) {
            throw $this->error;
        }

        return $this->limit;
    }
}
