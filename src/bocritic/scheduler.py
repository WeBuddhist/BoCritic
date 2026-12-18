"""Segment scheduler: the context each weighed location is judged in (ADR 0007).

The context is the base witness's segment around a location (a stretch of whole segments when a
location crosses a shad; locations whose stretches overlap share one). Within it the locations
settled by a rule carry their proposals before any weighing starts, so they count on both sides;
the locations left to weigh are judged in text order: each one with the proposals already made
on its left, and with the text on its right up to the next location left to weigh, or to the end
of the segment. Punctuation and formatting differences keep the base witness's text through the
rule that settles them.

Weighing goes in waves, the first location left to weigh in every segment, then the second, and
so on, so a model can score many segments in one batch.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from .reader import VariantLocation
from .segments import Segments


@dataclass(frozen=True)
class InSegment:
    """A location left to weigh (an index into the locations) and its context."""

    index: int
    left: str
    right: str


# Weighs one wave of locations in their contexts and returns the text proposed for each.
ProposeWave = Callable[[Sequence[InSegment]], Sequence[str]]


def weigh_left_to_right(
    locations: Sequence[VariantLocation],
    proposals: Sequence[str | None],
    segments: Segments,
    propose_wave: ProposeWave,
) -> None:
    """Weigh every location without a proposal (``None``), segment by segment, left to right.

    ``proposals`` holds the text a rule proposed for each location, ``None`` for those to weigh.
    """
    chosen = {i: p for i, p in enumerate(proposals) if p is not None}
    groups = _groups(locations, segments)
    waves = max((len(g.weighed(proposals)) for g in groups), default=0)
    for wave in range(waves):
        slots = []
        for group in groups:
            weighed = group.weighed(proposals)
            if wave < len(weighed):
                slots.append(group.context(segments.text, locations, chosen, weighed, wave))
        for slot, text in zip(slots, propose_wave(slots)):
            chosen[slot.index] = text


@dataclass
class _Group:
    """A stretch of whole segments and the locations in it, in text order."""

    start: int
    end: int
    members: list[int]

    def weighed(self, proposals: Sequence[str | None]) -> list[int]:
        return [i for i in self.members if proposals[i] is None]

    def context(
        self,
        text: str,
        locations: Sequence[VariantLocation],
        chosen: dict[int, str],
        weighed: list[int],
        wave: int,
    ) -> InSegment:
        index = weighed[wave]
        start, end = locations[index].base_span
        following = weighed[wave + 1] if wave + 1 < len(weighed) else None
        stop = locations[following].base_span[0] if following is not None else self.end
        before = [i for i in self.members if i < index]
        between = [i for i in self.members if index < i and (following is None or i < following)]
        return InSegment(
            index,
            _with_proposals(text, self.start, start, locations, chosen, before),
            _with_proposals(text, end, stop, locations, chosen, between),
        )


def _groups(locations: Sequence[VariantLocation], segments: Segments) -> list[_Group]:
    groups: list[_Group] = []
    for index, location in enumerate(locations):
        start, end = segments.around(*location.base_span)
        if groups and start < groups[-1].end:
            groups[-1].end = max(groups[-1].end, end)
            groups[-1].members.append(index)
        else:
            groups.append(_Group(start, end, [index]))
    return groups


def _with_proposals(
    text: str,
    start: int,
    end: int,
    locations: Sequence[VariantLocation],
    chosen: dict[int, str],
    members: list[int],
) -> str:
    """The base text from ``start`` to ``end`` with the members' proposals in place."""
    parts = []
    cursor = start
    for i in members:
        location_start, location_end = locations[i].base_span
        parts += [text[cursor:location_start], chosen[i]]
        cursor = location_end
    parts.append(text[cursor:end])
    return "".join(parts)
