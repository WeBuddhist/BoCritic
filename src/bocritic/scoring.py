"""Scorers: the one small interface the language model (KenLM) sits behind, and the model
configuration a run is given.

A scorer judges plain Tibetan text: ``score(texts)`` gives each text's log10 probability under
the model, or ``None`` for a text it cannot read. It is batched, so a model can score many
segments in one call. ``model`` names the model for the version stamp. Tests pass fakes.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol, Union

from .timing import stage


class Scorer(Protocol):
    model: str

    def score(self, texts: Sequence[str]) -> list[float | None]: ...


# A scorer, or the path to a model file to load one from.
ScorerOrPath = Union[Scorer, str, "os.PathLike[str]"]


@dataclass(frozen=True)
class Models:
    """The language models a run may use; each is optional and abstains when not given.

    ``kenlm`` is a scorer or the path to a KenLM binary model (memory-mapped when loaded).
    """

    kenlm: ScorerOrPath | None = None


def load(models: Models | None) -> dict[str, Scorer]:
    """The configured scorers, by weigher name, loading any given by path."""
    from .kenlm_scorer import KenlmScorer

    if models is None:
        return {}
    loaded: dict[str, Scorer] = {}
    with stage("models"):
        if models.kenlm is not None:
            loaded["kenlm"] = _loaded(models.kenlm, KenlmScorer.load)
    return loaded


def _loaded(scorer: ScorerOrPath, load_path) -> Scorer:
    if isinstance(scorer, (str, os.PathLike)):
        return load_path(scorer)
    return scorer
