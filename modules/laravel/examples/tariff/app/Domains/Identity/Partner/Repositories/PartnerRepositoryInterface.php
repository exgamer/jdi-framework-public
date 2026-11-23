<?php

declare(strict_types=1);

namespace App\Domains\Identity\Partner\Repositories;

use App\Domains\Identity\Partner\Entities\Partner;

/**
 * Партнёры.
 *
 * @author Имя Фамилия <name@example.com>
 */
interface PartnerRepositoryInterface
{
    /**
     * Не найден — null.
     */
    public function getById(int $id): ?Partner;
}
