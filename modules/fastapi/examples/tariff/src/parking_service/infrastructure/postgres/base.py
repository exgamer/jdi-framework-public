"""Общая база моделей хранения: соглашение имён ограничений — имена в миграциях и в ошибках БД предсказуемы."""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION = {
    "ix": "%(table_name)s_%(column_0_N_name)s_index",
    "uq": "%(table_name)s_%(column_0_N_name)s_unique",
    "ck": "%(table_name)s_%(constraint_name)s_check",
    "fk": "%(table_name)s_%(column_0_N_name)s_foreign",
    "pk": "%(table_name)s_pkey",
}


class Base(DeclarativeBase):
    """База моделей хранения: модель — не сущность домена, между ними — маппер модуля.

    Author: First Last <name@example.com>
    """

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
