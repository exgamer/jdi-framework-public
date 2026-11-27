"""Значение «не прислано» частичного обновления: отличает отсутствующее поле от присланного `null`."""

from enum import Enum
from typing import Final, Literal


class Unset(Enum):
    """Единственный член — маркер «поле не прислано»; тип поля `T | Unset`, сравнение — `is UNSET`.

    Author: First Last <name@example.com>
    """

    UNSET = "unset"


UNSET: Final[Literal[Unset.UNSET]] = Unset.UNSET
