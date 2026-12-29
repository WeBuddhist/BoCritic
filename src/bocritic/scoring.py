"""Scorers: the one small interface the language models (KenLM, ByT5) sit behind, and the model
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

    ``kenlm`` is a scorer, the path to a KenLM binary model (memory-mapped when loaded) or a Hugging
    Face repository, ``repo@revision`` (``bocritic.LANGUAGE_MODEL`` is the one BoCritic was tested with).
    ``byt5`` is a spell checker, or where to load the ByT5 spell checker (CTranslate2 int8) from:
    a local copy of the model repository or its ``ct2-int8`` directory, or a Hugging Face
    repository, ``repo`` or ``repo@revision`` (``bocritic.SPELL_CHECKER`` is the one BoCritic was
    tested with), downloaded with the token from ``HF_TOKEN`` or a stored login; or the URL of the
    spell checker service (the ``/score`` route of the ``tispell-byt5`` Modal app), token from ``BOCRITIC_BYT5_TOKEN``.
    ``byt5_endorse``: also correct every segment, to record endorsements (much slower). Off (the
    default), ByT5 only scores.
    """

    kenlm: ScorerOrPath | None = None
    byt5: SpellChecker | str | os.PathLike[str] | None = None
    byt5_endorse: bool = False


def load(models: Models | None) -> dict[str, Scorer]:
    """The configured scorers, by weigher name, loading any given by path."""
    from .byt5_scorer import ByT5Scorer
    from .kenlm_scorer import KenlmScorer

    if models is None:
        return {}
    loaded: dict[str, Scorer] = {}
    with stage("models"):
        if models.kenlm is not None:
            loaded["kenlm"] = _loaded(models.kenlm, KenlmScorer.load)
        if models.byt5 is not None:
            loaded["byt5"] = _loaded(models.byt5, ByT5Scorer.load)
    return loaded


def _loaded(scorer: ScorerOrPath, load_path) -> Scorer:
    if isinstance(scorer, (str, os.PathLike)):
        return load_path(scorer)
    return scorer
