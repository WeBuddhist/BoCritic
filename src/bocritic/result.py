"""The result of a run: the critical edition and a note at every variant location."""

from __future__ import annotations

import json
import types
import typing
from dataclasses import MISSING, dataclass, fields, is_dataclass
from enum import Enum
from typing import Any

from .policy import Policy
from .taxonomy import most_substantive


class ResolutionTag(str, Enum):
    """How the text at a variant location was settled: by which rule, or by weighing."""

    RULE_SHORTHAND_WRITTEN_OUT = "rule/shorthand_written_out"
    RULE_MODERN_SPELLING = "rule/modern_spelling"
    RULE_PREFERRED_SPELLING = "rule/preferred_spelling"
    RULE_CORRECT_PARTICLE = "rule/correct_particle"
    RULE_SANSKRIT_MOST_VOTES = "rule/sanskrit_most_votes"
    RULE_PUNCTUATION_OR_SPACING_ONLY = "rule/punctuation_or_spacing_only"
    WEIGHED_CLEAR_WINNER = "weighed/clear_winner"
    WEIGHED_SUPPORT_DISPUTED = "weighed/support_disputed"
    WEIGHED_LOW_CONFIDENCE = "weighed/low_confidence"
    WEIGHED_EQUAL_SCORES = "weighed/equal_scores"

    @classmethod
    def _missing_(cls, value: object) -> ResolutionTag | None:
        """Read a tag's name from before the rename, so that results saved with it still load."""
        return _FORMER_NAMES.get(value) if isinstance(value, str) else None

    @property
    def review(self) -> bool:
        """Whether a reviewer should look at this location first."""
        return self in _REVIEW

    @property
    def weighed(self) -> bool:
        return self.value.startswith("weighed")


_REVIEW = {
    ResolutionTag.WEIGHED_SUPPORT_DISPUTED,
    ResolutionTag.WEIGHED_LOW_CONFIDENCE,
    ResolutionTag.WEIGHED_EQUAL_SCORES,
}

# The tags' names until 2026-12-23.
_FORMER_NAMES = {
    "rule/typography": ResolutionTag.RULE_PUNCTUATION_OR_SPACING_ONLY,
    "rule/abbreviation": ResolutionTag.RULE_SHORTHAND_WRITTEN_OUT,
    "rule/archaic": ResolutionTag.RULE_MODERN_SPELLING,
    "rule/variant_spelling": ResolutionTag.RULE_PREFERRED_SPELLING,
    "rule/particle": ResolutionTag.RULE_CORRECT_PARTICLE,
    "rule/sanskrit_majority": ResolutionTag.RULE_SANSKRIT_MOST_VOTES,
    "weighed/support_tie": ResolutionTag.WEIGHED_SUPPORT_DISPUTED,
    "weighed/exact_tie": ResolutionTag.WEIGHED_EQUAL_SCORES,
    "weighed": ResolutionTag.WEIGHED_CLEAR_WINNER,
}


@dataclass(frozen=True)
class WeigherScore:
    """One relative weigher's score for a reading (0-100), ``None`` when it abstained."""

    weigher: str
    score: float | None
    raw: float | None = None


@dataclass(frozen=True)
class ReadingScore:
    """A reading's score breakdown at a weighed location.

    ``support`` is the reading's share of the votes (0-100), one per witness family, split among
    its members; ``families`` are the families (by sigla) with a member among its ``supporters``.
    ``endorsements`` are the other readings whose segment the ByT5 spell checker corrected into
    this reading's: it endorses this reading over them. They are shown, not counted.
    """

    support: float
    supporters: tuple[str, ...]
    families: tuple[tuple[str, ...], ...]
    weights: tuple[WeigherScore, ...]
    combined: float
    endorsements: tuple[str, ...] = ()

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
class RuleUse:
    """What a rule that settled a location went by.

    ``rule`` is the rule (``abbreviation``, ``archaic``, ``variant_spelling``, ``particle``,
    ``sanskrit_majority``); ``reference`` the BoOrtho entry (``boortho/lexicons/archaic.tsv:6``) or
    particle rule (``genitive``) it used; ``source`` the form it set aside and ``target`` the form
    it chose.
    """

    rule: str
    reference: str
    source: str
    target: str


@dataclass(frozen=True)
class RuleTried:
    """A rule that applied to a location but could not choose, and why (``reason``), with the
    BoOrtho entries or particle rules it looked at (``references``)."""

    rule: str
    reason: str
    references: tuple[str, ...] = ()


@dataclass(frozen=True)
class NoteReading:
    """A reading at a note, with its classes against the base witness's reading (``()`` for it).

    ``support`` is the reading's share of the votes (0-100), one per witness family, split among
    its members; a weighed location's ``score`` gives it again with the other weights.
    """

    text: str
    sigla: tuple[str, ...]
    classes: tuple[str, ...]
    chosen: bool
    score: ReadingScore | None = None
    support: float | None = None

    @property
    def difference_class(self) -> str | None:
        """The reading's most substantive class (its classes are ranked, least substantive first)."""
        return self.classes[-1] if self.classes else None


@dataclass(frozen=True)
class Note:
    """The record of one variant location.

    ``rules_used`` says what a rule that settled it went by (rule tags); ``rules_tried`` which
    rules applied but could not choose, and why (weighed tags).
    """

    rows: tuple[int, ...]
    start: int
    end: int
    readings: tuple[NoteReading, ...]
    tag: ResolutionTag
    weighing: Weighing | None = None
    rules_used: tuple[RuleUse, ...] = ()
    rules_tried: tuple[RuleTried, ...] = ()

    @property
    def review(self) -> bool:
        return self.tag.review

    @property
    def difference_class(self) -> str | None:
        """The location's class: the most substantive of its readings' classes."""
        return most_substantive(c for r in self.readings if (c := r.difference_class))


@dataclass(frozen=True)
class VersionStamp:
    """What produced the result: BoCritic, BoOrtho, the taxonomy, the models used and the policy
    (the default one for a result saved before there were any)."""

    bocritic: str
    boortho: str
    taxonomy: str
    models: tuple[str, ...]
    policy: Policy = Policy(homophones=None)


@dataclass(frozen=True)
class CriticalEdition:
    """A proposed critical edition: the critical text and a note at every variant location."""

    stamp: VersionStamp
    sigla: tuple[str, ...]
    base: int
    families: tuple[tuple[str, ...], ...]  # the run's witness families, by sigla
    text: str
    notes: tuple[Note, ...]

    def render(self) -> str:
        """The critical text with numbered note markers, then the notes."""
        from .render import render_plain

        return render_plain(self)

    def to_dict(self) -> dict[str, Any]:
        return encode(self)

    def to_json(self, **kwargs: Any) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, **kwargs)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CriticalEdition:
        return decode(cls, data)

    @classmethod
    def from_json(cls, encoded: str) -> CriticalEdition:
        return cls.from_dict(json.loads(encoded))


# Derived values written out for readers of the JSON, and ignored when reading it back.
_DERIVED = {Note: ("review", "difference_class"), NoteReading: ("difference_class",), ReadingScore: ("abstained",)}


# What a field meant in results saved before it was added, where that is not its default now.
_BEFORE: dict[type, dict[str, Any]] = {Policy: {"homophones": None}}


def encode(value: Any) -> Any:
    if is_dataclass(value):
        data = {f.name: encode(getattr(value, f.name)) for f in fields(value)}
        for name in _DERIVED.get(type(value), ()):
            data[name] = encode(getattr(value, name))
        return data
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, tuple):
        return [encode(v) for v in value]
    return value


def decode(kind: Any, data: Any) -> Any:
    if data is None:
        return None
    origin = typing.get_origin(kind)
    if origin in (typing.Union, types.UnionType):
        return decode(next(k for k in typing.get_args(kind) if k is not type(None)), data)
    if origin is tuple:
        return tuple(decode(typing.get_args(kind)[0], v) for v in data)
    if isinstance(kind, type) and is_dataclass(kind):
        data = {**_BEFORE.get(kind, {}), **data}
        hints = typing.get_type_hints(kind)
        # a field added since the result was saved takes its default
        known = [f for f in fields(kind) if f.name in data or f.default is MISSING]
        return kind(**{f.name: decode(hints[f.name], data[f.name]) for f in known})
    if isinstance(kind, type) and issubclass(kind, Enum):
        return kind(data)
    return data
