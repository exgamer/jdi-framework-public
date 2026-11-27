"""Идентификатор записи в пути: положительный `bigint`; иначе — 422 на поле параметра пути."""

from typing import Annotated

from fastapi import Path

MAX_ID = 2**63 - 1

RecordId = Annotated[int, Path(gt=0, le=MAX_ID)]
