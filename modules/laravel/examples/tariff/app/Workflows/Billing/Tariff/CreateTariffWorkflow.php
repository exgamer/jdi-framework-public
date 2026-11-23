<?php

declare(strict_types=1);

namespace App\Workflows\Billing\Tariff;

use App\Core\Exceptions\ValidationException;
use App\Core\Http\Client\ExternalServiceException;
use App\Domains\Billing\Tariff\DTO\NewTariffDto;
use App\Domains\Billing\Tariff\Entities\Tariff;
use App\Domains\Billing\Tariff\Repositories\PriceLimitRepositoryInterface;
use App\Domains\Billing\Tariff\Repositories\TariffRepositoryInterface;
use App\Domains\Billing\Tariff\Validators\TariffValidator;
use App\Domains\Identity\Partner\Repositories\PartnerRepositoryInterface;

/**
 * Создание тарифа активному партнёру в его валюте с ценой в пределах лимита внешнего реестра.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class CreateTariffWorkflow
{
    public function __construct(
        private readonly TariffRepositoryInterface $tariffRepository,
        private readonly PartnerRepositoryInterface $partnerRepository,
        private readonly PriceLimitRepositoryInterface $priceLimitRepository,
    ) {
    }

    /**
     * Значения — до чтений, своя БД — раньше внешнего реестра, одна запись — без транзакции. Партнёра отключили между
     * проверкой и записью — тариф создан: риск принят, внешний ключ держит только существование партнёра.
     *
     * @throws ValidationException значения, партнёр не найден или отключён, валюта не партнёра, цена выше лимита
     * @throws ExternalServiceException реестр лимитов не ответил
     */
    public function execute(NewTariffDto $dto): Tariff
    {
        $fields = TariffValidator::validateNew($dto);
        if ($fields !== []) {
            throw new ValidationException($fields);
        }

        $partner = $this->partnerRepository->getById($dto->partnerId);
        if ($partner === null) {
            throw ValidationException::forField('partner_id', 'партнёр не найден');
        }

        if (! $partner->isActive) {
            throw ValidationException::forField('partner_id', 'партнёр отключён');
        }

        if ($dto->currency !== $partner->currency) {
            throw ValidationException::forField('currency', "валюта тарифа должна совпадать с валютой партнёра ({$partner->currency->value})");
        }

        $limit = $this->priceLimitRepository->getByPartnerId($dto->partnerId);
        // Реестр не задал лимит — цена не ограничена
        if ($limit !== null && $dto->price > $limit->maxPrice) {
            throw ValidationException::forField('price', "цена выше лимита партнёра ({$limit->maxPrice})");
        }

        return $this->tariffRepository->create(Tariff::create($dto));
    }
}
