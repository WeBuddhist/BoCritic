"""KenLM fluency: a relative weigher, adapted from buda-base Pydurma's ``KenlmTokenWeigher``
(pydurma/weighers/token_weigher_kenlm.py, MIT), not imported (ADR 0005).

A reading's fit is what it adds to the log10 probability of its context, per syllable; the best
reading gets 100 and the others fall off by a factor of 10 per unit of log10 behind. The model
sees the text as syllables and shads separated by spaces, as it was trained.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .result import WeigherScore
from .scoring import Scorer
from .tibetan import lm_tokens, syllables
from .weigher import InContext, scaled_to_best

# The model BoCritic was tested with, on Hugging Face.
LANGUAGE_MODEL = "BDRC/BoKenlm-syl-heldout@e1e9e1052e9f2a89e403c9946149a3d47445f02e"
_BINARY = "model.binary"


class KenlmScorer:
    """A KenLM model behind the scoring interface."""

    def __init__(self, model: Any, name: str) -> None:
        self._model = model
        self.model = name

    @classmethod
    def load(cls, path: str | os.PathLike[str]) -> KenlmScorer:
        """Load a KenLM binary model, memory-mapped (read lazily) rather than read into memory: a file,
        or the ``model.binary`` of a Hugging Face repository, given as ``repo@revision``."""
        try:
            import kenlm
        except ImportError as error:  # pragma: no cover - depends on the environment
            raise ImportError(
                "KenLM is not installed: install BoCritic with the 'models' extra (pip install 'bocritic[models]')"
            ) from error
        config = kenlm.Config()
        config.load_method = kenlm.LoadMethod.LAZY
        file, name = _file(path)
        return cls(kenlm.Model(file, config), name)

    def score(self, texts: Sequence[str]) -> list[float | None]:
        return [self._model.score(" ".join(lm_tokens(text)), bos=False, eos=False) for text in texts]


def _file(where: str | os.PathLike[str]) -> tuple[str, str]:
    """The model's file and its name for the version stamp."""
    repo, _, revision = os.fspath(where).partition("@")
    if not revision or Path(where).exists():
        return os.fspath(where), Path(where).name
    from huggingface_hub import hf_hub_download

    file = Path(hf_hub_download(repo, _BINARY, revision=revision))
    return str(file), f"{repo}@{file.parent.name}"  # Hugging Face's snapshots are named by their commit


class KenlmWeigher:
    """Scores each reading by its fit in its context; abstains on a reading with no syllable."""

    name = "kenlm"

    def __init__(self, scorer: Scorer) -> None:
        self.scorer = scorer

    def weigh(self, locations: Sequence[InContext]) -> list[list[WeigherScore]]:
        texts: list[str] = []  # every text to score, the whole batch in one call
        asked = []  # per location: where each reading's text is in ``texts``, and the context's
        for location in locations:
            context = location.left + location.right
            placed: list[int | None] = []
            for reading in location.readings:
                if syllables(reading):
                    placed.append(len(texts))
                    texts.append(location.left + reading + location.right)
                else:
                    placed.append(None)
            alone = None
            if context and any(p is not None for p in placed):
                alone = len(texts)
                texts.append(context)
            asked.append((placed, alone))
        scored = self.scorer.score(texts) if texts else []
        return [
            self._scaled(location, [None if p is None else scored[p] for p in placed], _at(scored, alone))
            for location, (placed, alone) in zip(locations, asked)
        ]

    def _scaled(
        self, location: InContext, with_reading: list[float | None], without: float | None
    ) -> list[WeigherScore]:
        fits = [
            None if score is None or without is None else (score - without) / len(syllables(reading))
            for reading, score in zip(location.readings, with_reading)
        ]
        return scaled_to_best(self.name, fits)


def _at(scored: list[float | None], index: int | None) -> float | None:
    """The context's own score; a reading with no context around it adds to nothing (0)."""
    return 0.0 if index is None else scored[index]
