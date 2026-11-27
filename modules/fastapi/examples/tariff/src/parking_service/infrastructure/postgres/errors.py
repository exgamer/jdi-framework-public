"""Разбор ошибок БД: имя нарушенного ограничения — по нему репозиторий выбирает ошибку домена."""

from sqlalchemy.exc import IntegrityError


def violated_constraint(err: IntegrityError) -> str | None:
    """Имя ограничения из ошибки asyncpg под адаптером DBAPI; None — имени нет."""
    cause = err.orig.__cause__ if err.orig is not None else None
    name = getattr(cause, "constraint_name", None)
    return name if isinstance(name, str) else None
