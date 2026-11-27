"""Заглушки зависимостей, которые подменяет корень композиции (`bootstrap/container.py`, `dependency_overrides`), — край
HTTP знает только протоколы доменов, не инфраструктуру; тесты подменяют те же заглушки фейками."""

from typing import NoReturn


class NotWiredError(RuntimeError):
    """Корень композиции не подменил заглушку: приложение собрано неверно."""


def not_wired(name: str) -> NoReturn:
    raise NotWiredError(f"dependency {name!r} is not wired by the composition root")


def unit_of_work() -> object:
    """Единица работы запроса; объявляется как `Annotated[<протокол домена>, Depends(unit_of_work, scope="function")]`:
    сессия закрывается до отправки ответа."""
    not_wired("unit_of_work")


def unit_of_work_factory() -> object:
    """Фабрика коротких единиц работы (`async with factory() as uow`): сценарий закрывает чтение до внешнего вызова,
    аутентификация читает до тела маршрута — не в единице работы запроса."""
    not_wired("unit_of_work_factory")
