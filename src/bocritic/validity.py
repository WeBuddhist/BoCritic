"""Syllable validity: a relative weigher, as Pydurma's ValidBoTokenWeigher but per syllable."""

from __future__ import annotations

from collections.abc import Sequence

from .result import WeigherScore
from .tibetan import is_valid_syllable, syllables
from .weigher import InContext

WEIGHT_INVALID = 70


class ValidityWeigher:
    """100 for a reading of well-formed syllables, falling to 70 when all are invalid.

    Abstains on a reading with no syllable (an omission, shads alone).
    """

    name = "validity"

    def weigh(self, locations: Sequence[InContext]) -> list[list[WeigherScore]]:
        return [[WeigherScore(self.name, _validity(r)) for r in location.readings] for location in locations]


def _validity(reading: str) -> float | None:
    found = syllables(reading)
    if not found:
        return None
    invalid = sum(not is_valid_syllable(s) for s in found)
    return 100 - (100 - WEIGHT_INVALID) * invalid / len(found)
