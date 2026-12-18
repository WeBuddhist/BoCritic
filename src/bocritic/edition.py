"""Edition builder: applies the proposals to the base witness's text, sets it by the
typographic conventions and places the notes."""

from __future__ import annotations

from collections.abc import Sequence

from . import typographic_conventions
from .reader import VariantLocation


def apply_proposals(
    base_text: str, locations: Sequence[VariantLocation], proposals: Sequence[str]
) -> tuple[str, list[tuple[int, int]]]:
    """Return the critical text, set by the typographic conventions, and each location's
    ``(start, end)`` in it.

    ``proposals[i]`` is the text proposed for ``locations[i]``; locations are in text order.
    The conventions are judged across the boundaries between locations and the text around
    them, so a location's span covers its proposal as set.
    """
    parts: list[str] = []
    cursor = 0
    for location, proposal in zip(locations, proposals):
        start, end = location.base_span
        parts += [base_text[cursor:start], proposal]
        cursor = end
    parts.append(base_text[cursor:])
    parts = typographic_conventions.apply(parts)

    spans: list[tuple[int, int]] = []
    length = 0
    for kept, proposal in zip(parts[0::2], parts[1::2]):
        length += len(kept)
        spans.append((length, length + len(proposal)))
        length += len(proposal)
    return "".join(parts), spans
