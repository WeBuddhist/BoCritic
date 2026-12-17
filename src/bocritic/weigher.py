"""Weigher: proposes the reading with the highest combined score (ADR 0008).

The combined score is support (absolute: the reading's share of the witnesses) times the
mean of the relative weighers that did not abstain, over 100. Relative weighers are
pluggable: syllable validity now, KenLM and ByT5 fluency later, each a ``RelativeWeigher``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, Sequence

from .reader import VariantLocation
from .result import ReadingScore, ResolutionTag, Weighing, WeigherScore

MIN_CONFIDENCE = 60
SUPPORT = "support"


class RelativeWeigher(Protocol):
    """Scores every reading at a variant location, relative to the others, 0-100 or None.

    ``left`` and ``right`` are the text around the location in the critical edition being
    built; weighers that judge fluency read them, the others ignore them.
    """

    name: str

    def weigh(self, readings: Sequence[str], left: str, right: str) -> list[WeigherScore]: ...


@dataclass(frozen=True)
class Weighed:
    chosen: int
    tag: ResolutionTag
    weighing: Weighing
    scores: tuple[ReadingScore, ...]


def weigh(
    location: VariantLocation,
    sigla: Sequence[str],
    weighers: Sequence[RelativeWeigher],
    left: str = "",
    right: str = "",
) -> Weighed:
    readings = location.readings
    total = sum(len(r.witnesses) for r in readings)
    texts = [r.text for r in readings]
    relative = [w.weigh(texts, left, right) for w in weighers]
    scores = []
    for i, reading in enumerate(readings):
        support = 100 * len(reading.witnesses) / total
        weights = tuple(scores_of[i] for scores_of in relative)
        voting = [w.score for w in weights if w.score is not None]
        combined = support * sum(voting) / len(voting) / 100 if voting else support
        scores.append(ReadingScore(support, tuple(sigla[w] for w in reading.witnesses), weights, combined))

    # Exactly equal scores keep the base witness's reading (index 0), else the earliest.
    key = [round(s.combined, 9) for s in scores]
    chosen = max(range(len(scores)), key=lambda i: (key[i], -i))
    total_score = sum(s.combined for s in scores)
    confidence = 100 * scores[chosen].combined / total_score if total_score else 100.0
    tag = _tag(scores, key, chosen, confidence)
    weighing = Weighing(
        confidence=confidence,
        combination=f"{SUPPORT} × mean({', '.join(w.name for w in weighers)})",
        weighers=(SUPPORT, *(w.name for w in weighers)),
    )
    return Weighed(chosen, tag, weighing, tuple(scores))


def _tag(scores: list[ReadingScore], key: list[float], chosen: int, confidence: float) -> ResolutionTag:
    if key.count(key[chosen]) > 1:
        return ResolutionTag.WEIGHED_EXACT_TIE
    support = scores[chosen].support
    if any(s.support >= support for i, s in enumerate(scores) if i != chosen):
        return ResolutionTag.WEIGHED_SUPPORT_TIE
    if confidence < MIN_CONFIDENCE:
        return ResolutionTag.WEIGHED_LOW_CONFIDENCE
    return ResolutionTag.WEIGHED
