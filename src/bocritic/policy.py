"""The editor's choices for a run: how much each weigher counts, and when to ask for a review."""

from __future__ import annotations

import math
from dataclasses import dataclass, field, fields


@dataclass(frozen=True)
class Weights:
    """How much each weigher counts at a location no rule resolves. Only the proportions between
    ``validity``, ``kenlm`` and ``byt5`` matter: they weigh the mean of those three scores. That mean is
    multiplied by the reading's share of the votes raised to the power ``support``: 1 counts it in
    full, 0.5 brings a majority and a minority closer together, 0 leaves it out.

    A reading no other weigher can judge (an omission) has only its support to go by, so at a location
    with such a reading support counts in full at least. A weigher at 0 still runs and shows its
    scores; to skip a model, leave it out of ``Models``.
    """

    support: float = 1.0
    validity: float = 1.0
    kenlm: float = 1.0
    byt5: float = 1.0

    def __post_init__(self) -> None:
        for f in fields(self):
            value = getattr(self, f.name)
            if not (math.isfinite(value) and value >= 0):
                raise ValueError(f"the weight of {f.name} must be 0 or more, not {value}")
        if not any(getattr(self, f.name) for f in fields(self)):
            raise ValueError("at least one weight must be more than 0")

    def of(self, weigher: str) -> float:
        """The weight of a weigher by name (1 for one that has no setting here)."""
        return getattr(self, weigher, 1.0)


@dataclass(frozen=True)
class Policy:
    """``weights`` say what a weighed proposal goes by; a proposal with less than ``min_confidence``
    percent of its location's scores is tagged for review."""

    weights: Weights = field(default_factory=Weights)
    min_confidence: float = 60.0

    def __post_init__(self) -> None:
        if not 0 <= self.min_confidence <= 100:
            raise ValueError(f"min_confidence is a percentage, not {self.min_confidence}")
