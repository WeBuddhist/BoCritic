"""Scorers: the one small interface the language models (KenLM, ByT5) sit behind, and the model
configuration a run is given.

A scorer judges plain Tibetan text: ``score(texts)`` gives each text's log10 probability under
the model, or ``None`` for a text it cannot read. It is batched, so a model can score many
segments in one call. ``model`` names the model for the version stamp. Tests pass fakes.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol, Sequence, Union


class Scorer(Protocol):
    model: str

    def score(self, texts: Sequence[str]) -> list[float | None]: ...


class SpellChecker(Scorer, Protocol):
    """A scorer that can also correct: ``correct(texts)`` gives each text as the model would
    correct it, or ``None`` for a text it cannot read. ``score`` is the log10 probability that
    the model leaves the text unchanged."""

    def correct(self, texts: Sequence[str]) -> list[str | None]: ...


# A scorer, or the path to a model file to load one from.
ScorerOrPath = Union[Scorer, str, "os.PathLike[str]"]


@dataclass(frozen=True)
class Models:
    """The language models a run may use; each is optional and abstains when not given.

    ``kenlm`` is a scorer or the path to a KenLM binary model (memory-mapped when loaded).
    ``byt5`` is a spell checker, or where to load the ByT5 spell checker from.
    """

    kenlm: ScorerOrPath | None = None
    byt5: SpellChecker | str | os.PathLike[str] | None = None


def load(models: Models | None) -> dict[str, Scorer]:
    """The configured scorers, by weigher name, loading any given by path."""
    from .kenlm_scorer import KenlmScorer

    if models is None:
        return {}
    loaded: dict[str, Scorer] = {}
    if models.kenlm is not None:
        loaded["kenlm"] = _loaded(models.kenlm, KenlmScorer.load)
    if models.byt5 is not None:
        loaded["byt5"] = models.byt5  # type: ignore[assignment]
    return loaded


def _loaded(scorer: ScorerOrPath, load_path) -> Scorer:
    if isinstance(scorer, (str, os.PathLike)):
        return load_path(scorer)
    return scorer
