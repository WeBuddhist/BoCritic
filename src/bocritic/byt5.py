"""ByT5 fluency: how likely the spell checker (``BDRC/Bo-Spell-Checker``) is to leave a reading's
segment unchanged, a relative weigher scaled like KenLM's fit: the best reading gets 100 and the
others fall off by a factor of 10 per unit of log10 behind.

The spell checker also corrects each reading's segment once; when the correction is the segment
with another reading in place, it endorses that reading.
"""

from __future__ import annotations

from typing import Sequence

from .result import WeigherScore
from .scoring import SpellChecker
from .tibetan import syllables
from .weigher import InContext


class ByT5Weigher:
    """Scores each reading by the spell checker's fluency of its segment with the reading in
    place; abstains on a reading with no syllable and on a segment the spell checker cannot read."""

    name = "byt5"

    def __init__(self, checker: SpellChecker) -> None:
        self.checker = checker

    def weigh(self, locations: Sequence[InContext]) -> list[list[WeigherScore]]:
        texts, placed = _segments(locations)
        scored = self.checker.score(texts) if texts else []
        return [self._scaled([None if p is None else scored[p] for p in places]) for places in placed]

    def endorse(self, locations: Sequence[InContext]) -> list[list[tuple[str, ...]]]:
        texts, placed = _segments(locations)
        corrected = self.checker.correct(texts) if texts else []
        endorsed = []
        for location, places in zip(locations, placed):
            segments = [location.left + reading + location.right for reading in location.readings]
            endorsed.append(
                [
                    tuple(
                        source
                        for source, p in zip(location.readings, places)
                        if source != target and p is not None and corrected[p] == segment
                    )
                    for target, segment in zip(location.readings, segments)
                ]
            )
        return endorsed

    def _scaled(self, fluencies: list[float | None]) -> list[WeigherScore]:
        best = max((f for f in fluencies if f is not None), default=0.0)
        return [WeigherScore(self.name, None if f is None else 100 * 10 ** (f - best), f) for f in fluencies]


def _segments(locations: Sequence[InContext]) -> tuple[list[str], list[list[int | None]]]:
    """Every segment with a reading in place, the whole batch for one call, and per location where
    each reading's segment is in it (``None`` for a reading with no syllable)."""
    texts: list[str] = []
    placed: list[list[int | None]] = []
    for location in locations:
        placed.append([])
        for reading in location.readings:
            if syllables(reading):
                placed[-1].append(len(texts))
                texts.append(location.left + reading + location.right)
            else:
                placed[-1].append(None)
    return texts, placed
