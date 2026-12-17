"""ByT5 fluency: how likely the spell checker (``BDRC/Bo-Spell-Checker``) is to leave a reading's
segment unchanged, a relative weigher scaled like KenLM's fit: the best reading gets 100 and the
others fall off by a factor of 10 per unit of log10 behind.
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
        texts: list[str] = []  # every segment to score, the whole batch in one call
        placed: list[list[int | None]] = []  # per location: where each reading's segment is in ``texts``
        for location in locations:
            placed.append([])
            for reading in location.readings:
                if syllables(reading):
                    placed[-1].append(len(texts))
                    texts.append(location.left + reading + location.right)
                else:
                    placed[-1].append(None)
        scored = self.checker.score(texts) if texts else []
        return [self._scaled([None if p is None else scored[p] for p in places]) for places in placed]

    def _scaled(self, fluencies: list[float | None]) -> list[WeigherScore]:
        best = max((f for f in fluencies if f is not None), default=0.0)
        return [WeigherScore(self.name, None if f is None else 100 * 10 ** (f - best), f) for f in fluencies]
