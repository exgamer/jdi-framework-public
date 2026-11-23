<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Billing\Tariff\Http\Requests;

use App\Core\Http\Pagination\Page;
use App\Core\Http\Requests\ApiRequest;

/**
 * Формат query списка тарифов.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class IndexRequest extends ApiRequest
{
    /**
     * @return array<string, mixed>
     */
    public function rules(): array
    {
        return [
            'partner_id' => ['sometimes', ...self::idRules()],
        ] + Page::rules();
    }
}
