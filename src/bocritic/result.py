"""The result of a run: the critical edition and a note at every variant location."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ResolutionTag(str, Enum):
    """How the text at a variant location was settled: by which rule, or by weighing."""

    RULE_ABBREVIATION = "rule/abbreviation"
    RULE_ARCHAIC = "rule/archaic"
    RULE_VARIANT_SPELLING = "rule/variant_spelling"
    RULE_PARTICLE = "rule/particle"
    RULE_SANSKRIT_MAJORITY = "rule/sanskrit_majority"
    RULE_TYPOGRAPHY = "rule/typography"
    WEIGHED = "weighed"
    WEIGHED_SUPPORT_TIE = "weighed/support_tie"
    WEIGHED_LOW_CONFIDENCE = "weighed/low_confidence"
    WEIGHED_EXACT_TIE = "weighed/exact_tie"

    @property
    def review(self) -> bool:
        """Whether a reviewer should look at this location first."""
        return self in _REVIEW

    @property
    def weighed(self) -> bool:
        return self.value.startswith("weighed")


_REVIEW = {
    ResolutionTag.WEIGHED_SUPPORT_TIE,
    ResolutionTag.WEIGHED_LOW_CONFIDENCE,
    ResolutionTag.WEIGHED_EXACT_TIE,
}


@dataclass(frozen=True)
class WeigherScore:
    """One relative weigher's score for a reading (0-100), ``None`` when it abstained."""

    weigher: str
    score: float | None
    raw: float | None = None


@dataclass(frozen=True)
class ReadingScore:
    """A reading's score breakdown at a weighed location."""

    support: float
    supporters: tuple[str, ...]
    weights: tuple[WeigherScore, ...]
    combined: float

    def weight(self, weigher: str) -> float | None:
        return next(w.score for w in self.weights if w.weigher == weigher)

    @property
    def abstained(self) -> tuple[str, ...]:
        return tuple(w.weigher for w in self.weights if w.score is None)


@dataclass(frozen=True)
class Weighing:
    """How a weighed location was scored: the confidence, combination and weighers."""

    confidence: float
    combination: str
    weighers: tuple[str, ...]


@dataclass(frozen=True)
class NoteReading:
    text: str
    sigla: tuple[str, ...]
    chosen: bool
    score: ReadingScore | None = None


@dataclass(frozen=True)
class Note:
    rows: tuple[int, ...]
    start: int
    end: int
    readings: tuple[NoteReading, ...]
    tag: ResolutionTag
    weighing: Weighing | None = None

    @property
    def review(self) -> bool:
        return self.tag.review


@dataclass(frozen=True)
class CriticalEdition:
    text: str
    notes: tuple[Note, ...]
