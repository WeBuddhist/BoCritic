"""The particle rule: the particle BoOrtho's particle rules accept in context, when exactly one
reading fits.

A particle location is one whose readings differ from the base witness's only in particles (their
classes are case-marker classes, besides look-alike letters and typography). Each reading is put
in the base witness's segment and BoOrtho's ``particle_preview`` is run on it: a reading BoOrtho
wants to swap a particle of does not fit. A reading is chosen when it is the only one that fits
and BoOrtho swaps every other reading's particle to it (ADR 0004: a particle BoOrtho expects that
no witness has is never proposed), whatever its support (ADR 0006).
"""

from __future__ import annotations

import contextlib
import io
import warnings
from dataclasses import dataclass
from functools import lru_cache

from ..result import ResolutionTag, RuleTried, RuleUse
from ..taxonomy import TYPOGRAPHY
from ..tibetan import syllables
from ..unicode import graphical
from .core import Resolved, Situation

PARTICLE = frozenset({"case_marker/allomorph", "case_marker/change"})
# a misread particle is also a look-alike (གི / གྱི)
_ALONGSIDE = TYPOGRAPHY | {"visual_ocr_confusion"}

NONE = "no reading fits BoOrtho's particle rules"
SEVERAL = "several readings fit BoOrtho's particle rules"
UNATTESTED = "no witness has the particle BoOrtho expects"
MIXED = "a reading differs for another reason"


@dataclass(frozen=True)
class _Edit:
    """A particle swap BoOrtho would make in a placed reading."""

    start: int
    end: int
    found: str
    expected: str
    group: str


def particle(situation: Situation) -> Resolved | RuleTried | None:
    classes = situation.classes[1:]
    if not any(PARTICLE & set(cs) for cs in classes):
        return None
    if any(set(cs) - PARTICLE - _ALONGSIDE for cs in classes):
        return RuleTried("particle", MIXED)
    left, right = situation.left, situation.right
    placed = [left + text + right for text in situation.texts]
    edits = [_edits_in(p, len(left), len(left) + len(text)) for p, text in zip(placed, situation.texts)]
    fitting = [i for i, e in enumerate(edits) if not e]
    if not fitting:
        return _tried(NONE, edits)
    if len(fitting) > 1:
        return _tried(SEVERAL, edits)
    [chosen] = fitting
    target = _keys(placed[chosen])
    if any(_keys(_swapped(placed[q], edits[q])) != target for q in range(len(placed)) if q != chosen):
        return _tried(UNATTESTED, edits)
    used = dict.fromkeys(RuleUse("particle", e.group, e.found, e.expected) for es in edits for e in es)
    return Resolved(chosen, ResolutionTag.RULE_PARTICLE, tuple(used))


def _tried(reason: str, edits: list[tuple[_Edit, ...]]) -> RuleTried:
    return RuleTried("particle", reason, tuple(dict.fromkeys(e.group for es in edits for e in es)))


def _swapped(text: str, edits: tuple[_Edit, ...]) -> str:
    """``text`` with BoOrtho's swaps made."""
    for edit in sorted(edits, key=lambda e: e.start, reverse=True):
        text = text[: edit.start] + edit.expected + text[edit.end :]
    return text


def _keys(text: str) -> list[str]:
    return [graphical(s) for s in syllables(text)]


def _edits_in(text: str, start: int, end: int) -> tuple[_Edit, ...]:
    """The swaps BoOrtho would make on the particles within ``text[start:end]``."""
    return tuple(e for e in _edits(text) if e.start < end and e.end > start)


@lru_cache(maxsize=65536)
def _edits(text: str) -> tuple[_Edit, ...]:
    """The particle swaps BoOrtho would apply in ``text`` (not those it only suggests)."""
    with warnings.catch_warnings(), contextlib.redirect_stdout(io.StringIO()):  # botok's notices
        warnings.simplefilter("ignore")
        from boortho import particle_preview

        found = particle_preview(text)
    return tuple(_Edit(e.start, e.end, e.found, e.expected, e.group) for e in found if e.applicable)
