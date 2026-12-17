"""Edition builder: applies the proposals to the base witness's text and places the notes."""

from __future__ import annotations

from typing import Sequence

from .reader import VariantLocation


def apply_proposals(
    base_text: str, locations: Sequence[VariantLocation], proposals: Sequence[str]
) -> tuple[str, list[tuple[int, int]]]:
    """Return the critical text and each location's ``(start, end)`` in it.

    ``proposals[i]`` is the text proposed for ``locations[i]``; locations are in text order.
    """
    parts: list[str] = []
    spans: list[tuple[int, int]] = []
    cursor = 0
    length = 0
    for location, proposal in zip(locations, proposals):
        start, end = location.base_span
        kept = base_text[cursor:start]
        parts += [kept, proposal]
        length += len(kept)
        spans.append((length, length + len(proposal)))
        length += len(proposal)
        cursor = end
    parts.append(base_text[cursor:])
    return "".join(parts), spans
