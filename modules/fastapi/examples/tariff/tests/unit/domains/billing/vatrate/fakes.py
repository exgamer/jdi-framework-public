"""Фейк хранилища ставок НДС в памяти."""

from dataclasses import replace

from parking_service.domains.billing.vatrate.entity import VatRate


class InMemoryVatRateRepository:
    def __init__(self) -> None:
        self.rows: dict[int, VatRate] = {}

    async def get_by_id(self, vat_rate_id: int) -> VatRate | None:
        return self.rows.get(vat_rate_id)

    async def create(self, vat_rate: VatRate) -> VatRate:
        new_id = max(self.rows, default=0) + 1
        self.rows[new_id] = replace(vat_rate, id=new_id)
        return self.rows[new_id]


class FakeVatRateUnitOfWork:
    def __init__(self) -> None:
        self.vat_rates = InMemoryVatRateRepository()
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1
