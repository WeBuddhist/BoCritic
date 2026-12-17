"""BoOrtho's lexicons on the readings: whether BoOrtho maps one reading's word onto another's.

Abbreviations, archaic forms and variant spellings come from BoOrtho alone (ADR 0002), through
its public ``find_matches``: each reading is placed in the base witness's segment around its
variant location and BoOrtho finds its lexicon entries there, on whole syllables, longest match
first, with its single-syllable gate (a lone syllable counts only where BoOrtho's segmenter has it
as a whole word). A match that reaches past the reading into the segment is the word around the
reading, so a difference inside a word (one syllable of ཐམས་ཅད) is still found.

``find_matches`` reloads the lexicons on every call (~35 ms), so the readings of a run are
matched in one call (``Lexicons``), each placed text separated from the next by a shad, and
looked up afterwards by their placed text. The gate's segmenter is still run on each placed text
alone (``_EachAlone``), so that a placed text's matches are those of a call on it alone, whatever
else the run has.
"""

from __future__ import annotations

import contextlib
import io
import re
import warnings
from bisect import bisect_right
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import cached_property, lru_cache
from typing import Any

from .classify import MAX_SYLLABLES, classify
from .taxonomy import TYPOGRAPHY
from .unicode import graphical

# BoOrtho's replacement types, by BoCritic's class names.
KINDS = {"abbreviation": "abbreviation", "archaic": "archaic", "variant-spelling": "variant_spelling"}

_SEPARATOR = "།\n"  # between placed texts in a batch: no word crosses a shad
_LETTERS = re.compile("[ༀ༹ཀ-ཬཱ-ྼ]+")


@dataclass(frozen=True)
class Lookup:
    """A word of a reading that a BoOrtho entry maps onto another form.

    ``kind`` is BoCritic's class (``abbreviation``, ``archaic``, ``variant_spelling``); ``entry``
    names the lexicon row (``boortho/lexicons/archaic.tsv:6``); ``ambiguous`` is BoOrtho's flag
    (several targets, a source that is also a word, or a variant-spelling pair whose direction
    BoOrtho has not decided, which ``note`` then says).
    """

    kind: str
    source: str
    target: str
    entry: str
    ambiguous: bool
    note: str = ""

    @property
    def undecided(self) -> bool:
        """Whether BoOrtho has not decided the direction of this variant-spelling pair."""
        return self.note.startswith("direction undecided")


@dataclass(frozen=True)
class Relation:
    """What BoOrtho says about reading ``x`` against reading ``y`` at one variant location.

    ``onto``: words of ``x`` that BoOrtho maps onto ``y``'s words; ``back``: words of ``y`` mapped
    onto ``x``'s; ``stray``: words of either, where they differ, that BoOrtho maps onto something
    neither has there. ``unexplained`` counts the differing runs of syllables no word in ``onto``
    or ``back`` accounts for; ``typography`` gives the classes of what else differs (tsheg, shad,
    spaces) once BoOrtho's targets are in place.
    """

    onto: tuple[Lookup, ...] = ()
    back: tuple[Lookup, ...] = ()
    stray: tuple[Lookup, ...] = ()
    unexplained: int = 0
    typography: tuple[str, ...] = ()

    @property
    def explained(self) -> bool:
        """Whether BoOrtho accounts for every syllable that differs."""
        return not self.unexplained

    @property
    def kinds(self) -> set[str]:
        return {lookup.kind for lookup in self.onto + self.back}


@dataclass(frozen=True)
class _Syllable:
    start: int
    end: int
    key: str


class Lexicons:
    """BoOrtho's matches on placed readings, found in one batch.

    A reading is placed between ``left`` and ``right``, the base witness's segment around its
    location, of which ``WINDOW`` syllables on each side are kept: no lexicon word around a reading
    of one syllable is longer, but for 0.3% of the variant spellings.
    """

    def __init__(self, placed: Iterable[tuple[str, str, str]] = ()) -> None:
        texts = list(dict.fromkeys(_place(*p) for p in placed if len(_syllables(p[1])) <= MAX_SYLLABLES))
        self._relations: dict[tuple[str, str, str, str], Relation] = {}
        # BoOrtho's single-syllable gate segments the text it is given, which is most of the cost:
        # a first pass finds no words (every single-syllable match is gated out), and only the
        # texts with a single-syllable match go through the gate.
        self._matches = _batch(texts, gate=False)
        gated = [text for text, matches in self._matches.items() if any(not m.applicable for m in matches)]
        self._matches.update(_batch(gated, gate=True))

    def _matches_in(self, placed: str) -> tuple[Any, ...]:
        """BoOrtho's applicable matches in a placed reading, spans in it."""
        if placed not in self._matches:
            self._matches.update(_batch([placed], gate=True))
        return tuple(m for m in self._matches[placed] if m.applicable)

    def relation(self, left: str, x: str, y: str, right: str) -> Relation:
        """What BoOrtho says about reading ``x`` against reading ``y``, both between ``left`` and
        ``right``. Readings over ``MAX_SYLLABLES`` syllables are not looked up (no relation)."""
        left, right = _window(left, right)
        key = (left, x, y, right)
        if key not in self._relations:
            self._relations[key] = self._relate(left, x, y, right)
        return self._relations[key]

    def _relate(self, left: str, x: str, y: str, right: str) -> Relation:
        px, py = _Placed(left, x, right), _Placed(left, y, right)
        opcodes = SequenceMatcher(None, px.keys, py.keys, autojunk=False).get_opcodes()
        hunks = [op[1:] for op in opcodes if op[0] != "equal"]
        if not hunks:
            return Relation()
        if max(len(_syllables(x)), len(_syllables(y))) > MAX_SYLLABLES:
            return Relation(unexplained=len(hunks))
        onto, stray_x, explained_x, subs_x = self._onto(px, py, self._matches_in(px.text), opcodes, hunks, forward=True)
        back, stray_y, explained_y, subs_y = self._onto(
            py, px, self._matches_in(py.text), opcodes, hunks, forward=False
        )
        unexplained = sum(1 for h in hunks if h not in explained_x | explained_y)
        typography: tuple[str, ...] = ()
        if not unexplained:
            surface = classify(_substitute(px.text, subs_x), _substitute(py.text, subs_y))
            typography = surface if set(surface) <= TYPOGRAPHY else ()
        return Relation(onto, back, stray_x + stray_y, unexplained, typography)

    @staticmethod
    def _onto(
        source: _Placed,
        other: _Placed,
        matches: tuple[Any, ...],
        opcodes: Sequence[tuple[str, int, int, int, int]],
        hunks: list[tuple[int, int, int, int]],
        forward: bool,
    ) -> tuple[tuple[Lookup, ...], tuple[Lookup, ...], set[tuple[int, int, int, int]], list[tuple[int, int, str]]]:
        """The matches in ``source`` that map onto ``other`` and those that map elsewhere, the
        hunks they explain and the substitutions (span, target) that make ``source`` read as
        ``other``."""
        onto, stray, explained, subs = [], [], set(), []
        for match in matches:
            if match.end <= source.reading_start or match.start >= source.reading_end:
                continue  # in the shared segment, not in the reading
            i, j = source.syllable_range(match.start, match.end)
            # hunks as (i1, i2, j1, j2) from x's side; seen from y's side, swap them
            side = [h if forward else (h[2], h[3], h[0], h[1]) for h in hunks]
            touched = [k for k, (a, b, _, _) in enumerate(side) if a < j and b > i or (a == b and i < a < j)]
            if not touched:
                continue  # the word is the same in both readings
            lookup = _lookup(match, source.text)
            target = [graphical(s) for s in _syllables(match.target)]
            span = _onto_span(i, j, opcodes if forward else [_swap(op) for op in opcodes], other.keys, target)
            if span is not None and all(i <= side[k][0] and side[k][1] <= j for k in touched):
                bi, bj = span
                covered = {hunks[k] for k, (a, b, c, d) in enumerate(side) if i <= a and b <= j and bi <= c and d <= bj}
                onto.append(lookup)
                explained |= covered
                subs.append((match.start, match.end, match.target))
            else:
                stray.append(lookup)
        return tuple(onto), tuple(stray), explained, subs


WINDOW = 6  # syllables of the segment kept on each side of a reading


def _window(left: str, right: str) -> tuple[str, str]:
    """``WINDOW`` syllables of ``left`` (its end) and of ``right`` (its start)."""
    starts = [m.start() for m in _LETTERS.finditer(left)]
    ends = [m.end() for m in _LETTERS.finditer(right)]
    return (
        left[starts[-WINDOW] if len(starts) > WINDOW else 0 :],
        right[: ends[WINDOW - 1] if len(ends) > WINDOW else None],
    )


def _place(left: str, reading: str, right: str) -> str:
    left, right = _window(left, right)
    return left + reading + right


class _Placed:
    """A reading in its segment: ``left + reading + right``, with its syllables."""

    def __init__(self, left: str, reading: str, right: str) -> None:
        self.text = left + reading + right
        self.reading_start, self.reading_end = len(left), len(left) + len(reading)

    @cached_property
    def syllables(self) -> list[_Syllable]:
        return [_Syllable(m.start(), m.end(), graphical(m.group())) for m in _LETTERS.finditer(self.text)]

    @cached_property
    def keys(self) -> list[str]:
        return [s.key for s in self.syllables]

    def syllable_range(self, start: int, end: int) -> tuple[int, int]:
        """The syllables within ``text[start:end]``, as an index range."""
        inside = [k for k, s in enumerate(self.syllables) if start <= s.start and s.end <= end]
        return (inside[0], inside[-1] + 1) if inside else (0, 0)


def _swap(op: tuple[str, int, int, int, int]) -> tuple[str, int, int, int, int]:
    tag, i1, i2, j1, j2 = op
    return tag, j1, j2, i1, i2


def _onto_span(
    i: int, j: int, opcodes: Sequence[tuple[str, int, int, int, int]], keys: list[str], target: list[str]
) -> tuple[int, int] | None:
    """Where the syllables ``i:j`` of one reading fall in the other, if the other has ``target``
    there. A boundary next to an inserted run may fall on either side of it."""
    for bi in _positions(i, opcodes):
        for bj in _positions(j, opcodes):
            if keys[bi:bj] == target:
                return bi, bj
    return None


def _positions(p: int, opcodes: Sequence[tuple[str, int, int, int, int]]) -> list[int]:
    """Where position ``p`` of one side falls on the other side (none if it is inside a change)."""
    out = []
    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal" and i1 <= p <= i2:
            out.append(j1 + p - i1)
        elif p == i1:
            out.append(j1)
        elif p == i2:
            out.append(j2)
    return sorted(set(out))


def _substitute(text: str, subs: list[tuple[int, int, str]]) -> str:
    for start, end, target in sorted(subs, reverse=True):
        text = text[:start] + target + text[end:]
    return text


def _syllables(text: str) -> list[str]:
    return _LETTERS.findall(text)


def _lookup(match: Any, text: str) -> Lookup:
    return Lookup(
        kind=KINDS[match.replacement_type],
        source=text[match.start : match.end],
        target=match.target,
        entry=f"{match.entry.lexicon}:{match.entry.row}",
        ambiguous=match.ambiguous,
        note=match.note,
    )


@dataclass(frozen=True)
class _Shifted:
    """A BoOrtho match, its span moved into one placed text."""

    replacement_type: str
    target: str
    ambiguous: bool
    entry: Any
    note: str
    start: int
    end: int
    applicable: bool


def _shifted(match: Any, offset: int) -> _Shifted:
    return _Shifted(
        match.replacement_type,
        match.target,
        match.ambiguous,
        match.entry,
        match.note,
        match.start - offset,
        match.end - offset,
        match.applicable,
    )


class _NoWords:
    """A segmenter that finds no words."""

    def word_spans(self, text: str) -> list[tuple[int, int]]:
        return []

    def sentence_spans(self, text: str) -> list[tuple[int, int]]:
        return [(0, len(text))]


class _EachAlone:
    """BoOrtho's segmenter on each text of a batch alone, so that the single-syllable gate decides
    on a text as a call on that text alone does, whatever else is in the batch."""

    def __init__(self, texts: list[str], starts: list[int]) -> None:
        self._texts = texts
        self._starts = starts

    def word_spans(self, text: str) -> list[tuple[int, int]]:
        return [(at + s, at + e) for t, at in zip(self._texts, self._starts) for s, e in _words_alone(t)]

    def sentence_spans(self, text: str) -> list[tuple[int, int]]:
        return [(at, at + len(t)) for t, at in zip(self._texts, self._starts)]


@lru_cache(maxsize=65536)
def _words_alone(text: str) -> tuple[tuple[int, int], ...]:
    """The word spans BoOrtho's default segmenter finds in ``text`` alone."""
    from boortho import default_segmenter

    return tuple(default_segmenter().word_spans(text))


def _batch(texts: list[str], gate: bool) -> dict[str, tuple[_Shifted, ...]]:
    """BoOrtho's matches in each text, from one call on them all (``gate``: with the single-syllable
    gate deciding on each text alone, else with every single-syllable match gated out)."""
    if not texts:
        return {}
    starts, offset = [], 0
    for text in texts:
        starts.append(offset)
        offset += len(text) + len(_SEPARATOR)
    segmenter = _EachAlone(texts, starts) if gate else _NoWords()
    found: dict[str, list[_Shifted]] = {text: [] for text in texts}
    for match in _find_matches(_SEPARATOR.join(texts), segmenter):
        i = bisect_right(starts, match.start) - 1
        found[texts[i]].append(_shifted(match, starts[i]))
    return {text: tuple(matches) for text, matches in found.items()}


def _find_matches(text: str, segmenter: Any) -> list[Any]:
    with warnings.catch_warnings(), contextlib.redirect_stdout(io.StringIO()):  # botok's notices
        warnings.simplefilter("ignore")
        from boortho import find_matches

        return find_matches(text, segmenter=segmenter)
