"""KenLM fluency: a relative weigher, adapted from buda-base Pydurma's ``KenlmTokenWeigher``
(pydurma/weighers/token_weigher_kenlm.py, MIT), not imported (ADR 0005).

A reading's fit is what it adds to the log10 probability of its context, per syllable; the best
reading gets 100 and the others fall off by a factor of 10 per unit of log10 behind. The model
sees the text as syllables and shads separated by spaces, as it was trained.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Sequence

from .result import WeigherScore
from .scoring import Scorer
from .tibetan import lm_tokens, syllables


class KenlmScorer:
    """A KenLM model behind the scoring interface."""

    def __init__(self, model: Any, name: str) -> None:
        self._model = model
        self.model = name

    @classmethod
    def load(cls, path: str | os.PathLike[str]) -> KenlmScorer:
        """Load a KenLM binary model, memory-mapped (read lazily) rather than read into memory."""
        try:
            import kenlm
        except ImportError as error:  # pragma: no cover - depends on the environment
            raise ImportError(
                "KenLM is not installed: install BoCritic with the 'models' extra (pip install 'bocritic[models]')"
            ) from error
        config = kenlm.Config()
        config.load_method = kenlm.LoadMethod.LAZY
        return cls(kenlm.Model(os.fspath(path), config), Path(path).name)

    def score(self, texts: Sequence[str]) -> list[float | None]:
        return [self._model.score(" ".join(lm_tokens(text)), bos=False, eos=False) for text in texts]


class KenlmWeigher:
    """Scores each reading by its fit in its context; abstains on a reading with no syllable."""

    name = "kenlm"

    def __init__(self, scorer: Scorer) -> None:
        self.scorer = scorer

    def weigh(self, readings: Sequence[str], left: str, right: str) -> list[WeigherScore]:
        counts = [len(syllables(reading)) for reading in readings]
        scored = [left + reading + right for reading, count in zip(readings, counts) if count]
        if not scored:
            return [WeigherScore(self.name, None) for _ in readings]
        *with_reading, without = self.scorer.score([*scored, left + right]) if left or right else [
            *self.scorer.score(scored),
            0.0,
        ]
        found = iter(with_reading)
        fits: list[float | None] = []
        for count in counts:
            score = next(found) if count else None
            fits.append(None if score is None or without is None else (score - without) / count)
        best = max((fit for fit in fits if fit is not None), default=None)
        return [
            WeigherScore(self.name, None if fit is None or best is None else 100 * 10 ** (fit - best), fit)
            for fit in fits
        ]
