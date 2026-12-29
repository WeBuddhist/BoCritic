"""Weigher: proposes the reading with the highest combined score (ADR 0008).

The combined score is support (absolute: the reading's share of the votes, one per witness
family, split among its members) times the mean of the relative weighers that did not abstain,
over 100. Relative weighers are pluggable, each a ``RelativeWeigher``: syllable validity always,
and KenLM fit and ByT5 fluency when their models are given. How much each one counts, support
included, is the policy's ``Weights`` (ADR 0010); all count alike by default.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from .families import Families, tie_key
from .policy import Policy, Weights
from .reader import VariantLocation
from .result import ReadingScore, ResolutionTag, WeigherScore, Weighing
from .timing import stage

SUPPORT = "support"


@dataclass(frozen=True)
class InContext:
    """A location's readings and the text around it in the critical edition being built."""

    readings: tuple[str, ...]
    left: str = ""
    right: str = ""


class RelativeWeigher(Protocol):
    """Scores every reading at a variant location, relative to the others, 0-100 or None.

    It is given a batch of locations at once, each with the text around it; weighers that judge
    fluency read that text, the others ignore it.
    """

    name: str

    def weigh(self, locations: Sequence[InContext]) -> list[list[WeigherScore]]: ...


@runtime_checkable
class Endorser(Protocol):
    """A weigher that can also endorse: for each reading at each location, the other readings
    it would correct into this one. Endorsements are shown in the note, not counted."""

    def endorse(self, locations: Sequence[InContext]) -> list[list[tuple[str, ...]]]: ...


def scaled_to_best(weigher: str, log10s: Sequence[float | None]) -> list[WeigherScore]:
    """Each reading's log10 value (a fit, a fluency) as a score: the best gets 100 and the others
    fall off by a factor of 10 per unit of log10 behind; ``None`` abstains. The raw value is kept."""
    best = max((v for v in log10s if v is not None), default=0.0)
    return [WeigherScore(weigher, None if v is None else 100 * 10 ** (v - best), v) for v in log10s]


@dataclass(frozen=True)
class Weighed:
    chosen: int
    tag: ResolutionTag
    weighing: Weighing
    scores: tuple[ReadingScore, ...]


def weigh(
    locations: Sequence[VariantLocation],
    contexts: Sequence[tuple[str, str]],
    sigla: Sequence[str],
    weighers: Sequence[RelativeWeigher],
    families: Families,
    policy: Policy = Policy(),
    homophones: Sequence[bool] = (),
) -> list[Weighed]:
    """Weigh a batch of locations, each in its ``(left, right)`` context. ``homophones`` says at which
    ones all the readings sound the same."""
    batch = [InContext(tuple(r.text for r in location.readings), *lr) for location, lr in zip(locations, contexts)]
    relative, endorsed = [], []
    for weigher in weighers:
        with stage(weigher.name):
            relative.append(weigher.weigh(batch))
            if isinstance(weigher, Endorser) and getattr(weigher, "endorses", True):
                endorsed.append(weigher.endorse(batch))
    return [
        _weigh(
            location,
            [scores[i] for scores in relative],
            [tuple(e for by in endorsed for e in by[i][r]) for r in range(len(location.readings))],
            sigla,
            weighers,
            families,
            policy,
            bool(homophones) and homophones[i],
        )
        for i, location in enumerate(locations)
    ]


def _weigh(
    location: VariantLocation,
    relative: list[list[WeigherScore]],
    endorsements: list[tuple[str, ...]],
    sigla: Sequence[str],
    weighers: Sequence[RelativeWeigher],
    families: Families,
    policy: Policy,
    homophones: bool,
) -> Weighed:
    readings = location.readings
    weights = policy.weights
    if homophones and policy.homophones is not None and _all_scored("kenlm", relative, weighers):
        weights = policy.homophones
    weights_by = [weights.of(w.name) for w in weighers]
    judged = [_mean([scores_of[i].score for scores_of in relative], weights_by) for i in range(len(readings))]
    # Support is all there is to go by for a reading nothing else judges, so it counts in full there.
    power = weights.support if None not in judged else max(1.0, weights.support)
    scores = []
    for i, reading in enumerate(readings):
        support = families.support(reading.witnesses)
        given = tuple(scores_of[i] for scores_of in relative)
        votes = support if power == 1 else 100 * (support / 100) ** power
        mean = judged[i]
        combined = votes if mean is None else votes * mean / 100
        scores.append(
            ReadingScore(
                support=support,
                supporters=tuple(sigla[w] for w in reading.witnesses),
                families=tuple(tuple(sigla[w] for w in f) for f in families.voting(reading.witnesses)),
                weights=given,
                combined=combined,
                endorsements=endorsements[i],
            )
        )

    # Exactly equal scores keep the base witness's reading (index 0), else the earliest.
    key = [tie_key(s.combined) for s in scores]
    chosen = max(range(len(scores)), key=lambda i: (key[i], -i))
    total_score = sum(s.combined for s in scores)
    confidence = 100 * scores[chosen].combined / total_score if total_score else 100.0
    tag = _tag(scores, key, chosen, confidence, policy.min_confidence, by_support=power > 0)
    weighing = Weighing(
        confidence=confidence,
        combination=_combination([w.name for w in weighers], weights, power),
        weighers=(SUPPORT, *(w.name for w in weighers)),
    )
    return Weighed(chosen, tag, weighing, tuple(scores))


def _all_scored(name: str, relative: list[list[WeigherScore]], weighers: Sequence[RelativeWeigher]) -> bool:
    """Whether the weigher called ``name`` runs and scored every reading."""
    return any(w.name == name and all(s.score is not None for s in scores) for w, scores in zip(weighers, relative))


def _mean(scores: Sequence[float | None], weights: Sequence[float]) -> float | None:
    """The weighted mean of the scores that count, ``None`` when there are none."""
    counted = [(s, w) for s, w in zip(scores, weights) if s is not None and w > 0]
    if not counted:
        return None
    return sum(s * w for s, w in counted) / sum(w for _, w in counted)


def _combination(names: Sequence[str], weights: Weights, power: float) -> str:
    """How the scores were combined, for the note: ``support^0.5 × mean(validity, 2 kenlm)``."""
    counted = [(n, weights.of(n)) for n in names if weights.of(n) > 0]
    mean = f"mean({', '.join(n if w == 1 else f'{w:g} {n}' for n, w in counted)})" if counted else ""
    support = "" if power == 0 else SUPPORT if power == 1 else f"{SUPPORT}^{power:g}"
    return " × ".join(part for part in (support, mean) if part)


def _tag(
    scores: list[ReadingScore],
    key: list[float],
    chosen: int,
    confidence: float,
    min_confidence: float,
    by_support: bool,
) -> ResolutionTag:
    if key.count(key[chosen]) > 1:
        return ResolutionTag.WEIGHED_EQUAL_SCORES
    # A clear lead is a lead in family support and in witnesses: any rival with as much of
    # either makes it a tie in support. An editor who left support out did not ask for it.
    lead = scores[chosen]
    if by_support and any(
        s.support >= lead.support or len(s.supporters) >= len(lead.supporters)
        for i, s in enumerate(scores)
        if i != chosen
    ):
        return ResolutionTag.WEIGHED_SUPPORT_DISPUTED
    if confidence < min_confidence:
        return ResolutionTag.WEIGHED_LOW_CONFIDENCE
    return ResolutionTag.WEIGHED_CLEAR_WINNER
