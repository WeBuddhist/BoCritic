"""Witness check: are these files versions of the same text? To run before collating.

A wrong file among the witnesses makes nearly every row of a collation a variant location. It shows
without collating: two versions of a text share most of their sequences of three syllables, in the
same order, however different their layout. Two different texts share some by chance, more the longer
they are (up to 23% of a short text's are somewhere in a large volume), but scattered: next to none
are in place. ADR 0011 has the measurements the thresholds come from.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from statistics import median
from typing import Any

from .result import encode
from .tibetan import syllables

SEQUENCE = 3  # syllables
APART = 20  # syllables
SAME_TEXT = 0.06  # sharing this much of either one's sequences, in place, two witnesses have a text in common
PARTIAL = 0.5  # covering less than this much of what the other covers, a witness is a part of it
MIN_SEQUENCES = 20  # with fewer, a witness is too short to tell


class WitnessMatch(str, Enum):
    """What a witness is next to the text most witnesses have."""

    SAME_TEXT = "same_text"
    PART_OF_TEXT = "part_of_text"  # a fragment, or a file cut short
    CONTAINS_MORE = "contains_more"  # the text and much else: a collection, a commentary quoting it
    DIFFERENT_TEXT = "different_text"
    UNCLEAR = "unclear"  # the witnesses don't match, and no text has more of them than any other
    TOO_SHORT = "too_short"


@dataclass(frozen=True)
class CheckedWitness:
    """``own`` is the share (0-1) of the witness's sequences that the other witnesses of the text have,
    ``covered`` the share of theirs that it has: the median over those witnesses. For a different text
    they are the shares with the text's witnesses, and when no text stands out, with the closest witness."""

    siglum: str
    match: WitnessMatch
    own: float
    covered: float


@dataclass(frozen=True)
class WitnessCheck:
    """``groups`` are the witnesses, by sigla, that have a text in common, the largest group first;
    ``shared[i][j]`` is the share of witness i's sequences that witness j has in place."""

    witnesses: tuple[CheckedWitness, ...]
    groups: tuple[tuple[str, ...], ...]
    shared: tuple[tuple[float, ...], ...]

    @property
    def text_found(self) -> bool:
        """Whether one group is larger than any other. If not (two files that don't match), there is a
        wrong file but nothing says which, and the witnesses are marked as unclear."""
        return len(self.groups) == 1 or (len(self.groups) > 1 and len(self.groups[0]) > len(self.groups[1]))

    @property
    def suspects(self) -> tuple[str, ...]:
        """The witnesses that look like a different text."""
        return tuple(w.siglum for w in self.witnesses if w.match is WitnessMatch.DIFFERENT_TEXT)

    def to_dict(self) -> dict[str, Any]:
        return {**encode(self), "text_found": self.text_found, "suspects": list(self.suspects)}


def check_witnesses(texts: Sequence[str], sigla: Sequence[str]) -> WitnessCheck:
    """Find the witnesses that look like a different text, a part of the text or more than it."""
    if len(texts) != len(sigla):
        raise ValueError(f"{len(sigla)} sigla for {len(texts)} texts")
    n = len(texts)
    sequences = [_Sequences(text) for text in texts]
    shared = [[float(i == j) for j in range(n)] for i in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            shared[i][j], shared[j][i] = _shared(sequences[i], sequences[j])
    long_enough = [w for w in range(n) if len(sequences[w].first) >= MIN_SEQUENCES]
    groups = _groups(long_enough, shared)
    main = groups[0] if len(groups) == 1 or (groups and len(groups[0]) > len(groups[1])) else []
    return WitnessCheck(
        witnesses=tuple(_checked(w, sigla[w], main, long_enough, shared) for w in range(n)),
        groups=tuple(tuple(sigla[w] for w in g) for g in groups),
        shared=tuple(tuple(row) for row in shared),
    )


class _Sequences:
    """A text's sequences of syllables, and where each first starts."""

    def __init__(self, text: str) -> None:
        found = syllables(text)
        self.first: dict[tuple[str, ...], int] = {}
        for position, sequence in enumerate(zip(*(found[i:] for i in range(SEQUENCE)))):
            self.first.setdefault(sequence, position)


def _shared(a: _Sequences, b: _Sequences) -> tuple[float, float]:
    """The share of a's sequences that b has, and of b's that a has, both times how much of what they
    share is in place."""
    common = len(a.first.keys() & b.first.keys())
    if not common:
        return 0.0, 0.0
    kept = common * _in_place(a, b)
    return kept / len(a.first), kept / len(b.first)


def _in_place(a: _Sequences, b: _Sequences) -> float:
    """The share (0-1) of the sequences both texts have that first come about as far, in both texts, from
    another one at least ``APART`` syllables on or back: farther than a stock phrase reaches."""
    anchors = [(position, b.first[sequence]) for sequence, position in a.first.items() if sequence in b.first]
    if not anchors:
        return 0.0
    kept = [False] * len(anchors)
    ahead = 0
    for i, (in_a, in_b) in enumerate(anchors):  # in the order of a's text, as ``first`` is
        while ahead < len(anchors) and anchors[ahead][0] < in_a + APART:
            ahead += 1
        if ahead == len(anchors):
            break
        distance = anchors[ahead][0] - in_a
        if abs(anchors[ahead][1] - in_b - distance) <= distance / 2:
            kept[i] = kept[ahead] = True
    return sum(kept) / len(anchors)


def _groups(witnesses: Sequence[int], shared: Sequence[Sequence[float]]) -> list[list[int]]:
    """The witnesses linked, directly or through others, by a text in common; the largest group first,
    then in witness order. Either direction links two: a fragment shares its all with a long text that
    shares little with it."""
    groups: list[list[int]] = []
    for w in witnesses:
        linked = [g for g in groups if any(max(shared[w][o], shared[o][w]) >= SAME_TEXT for o in g)]
        groups = [g for g in groups if g not in linked] + [sorted([w, *(o for g in linked for o in g)])]
    return sorted(groups, key=lambda g: (-len(g), g[0]))


def _checked(
    w: int, siglum: str, main: Sequence[int], candidates: Sequence[int], shared: Sequence[Sequence[float]]
) -> CheckedWitness:
    others = [o for o in main if o != w]
    if not others:  # no text stands out, or this is the only witness
        rest = [o for o in candidates if o != w]
        others = [max(rest, key=lambda o: shared[w][o])] if rest else []
    own = median(shared[w][o] for o in others) if others else 0.0
    covered = median(shared[o][w] for o in others) if others else 0.0
    if w not in candidates:
        match = WitnessMatch.TOO_SHORT
    elif not main:
        match = WitnessMatch.UNCLEAR
    elif w not in main:
        match = WitnessMatch.DIFFERENT_TEXT
    elif covered < PARTIAL * own:
        match = WitnessMatch.PART_OF_TEXT
    elif own < PARTIAL * covered:
        match = WitnessMatch.CONTAINS_MORE
    else:
        match = WitnessMatch.SAME_TEXT
    return CheckedWitness(siglum, match, own, covered)
