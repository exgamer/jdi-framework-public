<?php

declare(strict_types=1);

namespace App\Domains\Billing\Tariff\Commands;

use App\Core\Exceptions\ValidationException;
use App\Domains\Billing\Tariff\Repositories\TariffRepositoryInterface;

/**
 * Переход «отключён» для выбранных тарифов: список id во входе — поиск в скоупе одним запросом, не найденный или чужой —
 * 422 без записи; затем один условный UPDATE с тем же скоупом. Уже отключённые не меняются — повтор безопасен.
 *
 * @author Имя Фамилия <name@example.com>
 */
final class DeactivateTariffsCommand
{
    public function __construct(
        private readonly TariffRepositoryInterface $repository,
    ) {
    }

    /**
     * @param list<int> $ids без повторов (Request — distinct)
     * @param ?list<int> $partnerIds null — без ограничения
     *
     * @return int сколько тарифов отключено
     *
     * @throws ValidationException тариф не найден или чужой
     */
    public function execute(array $ids, ?array $partnerIds): int
    {
        $foundIds = $this->repository->getIdsInScope($ids, $partnerIds);
        $missingIds = array_values(array_diff($ids, $foundIds));

        // Один текст для «нет» и «чужой»: ответ не выдаёт, что тариф чужого партнёра существует
        if ($missingIds !== []) {
            throw ValidationException::forField('ids', 'тарифы не найдены: ' . implode(', ', $missingIds));
        }

        return $this->repository->deactivateMany($ids, $partnerIds);
    }
}
