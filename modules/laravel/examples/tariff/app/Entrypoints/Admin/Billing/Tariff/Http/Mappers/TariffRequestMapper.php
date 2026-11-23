<?php

declare(strict_types=1);

namespace App\Entrypoints\Admin\Billing\Tariff\Http\Mappers;

use App\Common\Enums\CurrencyEnum;
use App\Core\Http\Pagination\Page;
use App\Domains\Billing\Tariff\DTO\NewTariffDto;
use App\Domains\Billing\Tariff\DTO\TariffPatchDto;
use App\Domains\Billing\Tariff\DTO\TariffSearchDto;
use App\Entrypoints\Admin\Billing\Tariff\Http\Requests\CreateRequest;
use App\Entrypoints\Admin\Billing\Tariff\Http\Requests\IndexRequest;
use App\Entrypoints\Admin\Billing\Tariff\Http\Requests\UpdateRequest;

/**
 * Проверенный запрос админки → DTO домена; ключи уже проверил FormRequest.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class TariffRequestMapper
{
    /**
     * @param ?list<int> $partnerIds скоуп администратора: null — без ограничения
     */
    public static function toSearch(IndexRequest $request, Page $page, ?array $partnerIds): TariffSearchDto
    {
        $validated = $request->validated();

        return new TariffSearchDto(
            partnerId: array_key_exists('partner_id', $validated) ? (int) $validated['partner_id'] : null,
            partnerIds: $partnerIds,
            page: $page->page,
            perPage: $page->perPage,
        );
    }

    public static function toNewTariff(CreateRequest $request): NewTariffDto
    {
        $validated = $request->validated();

        return new NewTariffDto(
            partnerId: (int) $validated['partner_id'],
            name: (string) $validated['name'],
            currency: CurrencyEnum::from((string) $validated['currency']),
            graceMinutes: (int) $validated['grace_minutes'],
            price: (int) $validated['price'],
        );
    }

    public static function toPatch(UpdateRequest $request): TariffPatchDto
    {
        $validated = $request->validated();

        return new TariffPatchDto(
            name: array_key_exists('name', $validated) ? (string) $validated['name'] : null,
            graceMinutes: array_key_exists('grace_minutes', $validated) ? (int) $validated['grace_minutes'] : null,
        );
    }
}
