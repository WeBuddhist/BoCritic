"""Collated edition reader: turns Pydurma's post-processed token matrix into variant locations.

The matrix is read as plain data (ADR 0005): one row per aligned position, one cell per
witness, base witness in column 0. A cell is ``(start, end, position_increment,
normalized_string)`` or ``None`` for a gap. Readings are cut from the original texts at
``start:end``, never taken from the normalized strings.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

Cell = Sequence | None
Span = tuple[int, int]


@dataclass(frozen=True)
class Reading:
    """What a group of witnesses has at a variant location ('' for an omission)."""

    text: str
    witnesses: tuple[int, ...]


@dataclass(frozen=True)
class VariantLocation:
    """Where the witnesses differ. ``spans`` is where each witness's reading sits in its text; an
    empty span ``(p, p)`` is where a witness without a reading would have it."""

    rows: tuple[int, ...]
    readings: tuple[Reading, ...]  # the base witness's reading first
    spans: tuple[Span, ...]

    @property
    def base_span(self) -> Span:
        return self.spans[0]


def validate(matrix: Sequence[Sequence[Cell]], texts: Sequence[str], sigla: Sequence[str]) -> None:
    """Fail at once, with a clear message, when the matrix and the texts don't match."""
    width = len(matrix[0]) if matrix else len(sigla)
    for index, row in enumerate(matrix):
        if len(row) != width:
            raise ValueError(f"row {index} has {len(row)} cells, row 0 has {width}")
    if len(sigla) != width:
        raise ValueError(f"{len(sigla)} sigla for {width} witness columns")
    if len(texts) != width:
        raise ValueError(f"{len(texts)} texts for {width} witness columns")
    for index, row in enumerate(matrix):
        for witness, cell in enumerate(row):
            if cell is None:
                continue
            start, end = cell[0], cell[1]
            if not 0 <= start <= end <= len(texts[witness]):
                raise ValueError(
                    f"row {index}, witness {sigla[witness]}: cell {tuple(cell)} is outside its text "
                    f"({len(texts[witness])} characters)"
                )


def read_locations(matrix: Sequence[Sequence[Cell]], texts: Sequence[str]) -> list[VariantLocation]:
    locations = []
    ends = [0] * len(texts)
    for index, row in enumerate(matrix):
        spans = tuple((end, end) if cell is None else (cell[0], cell[1]) for cell, end in zip(row, ends))
        ends = [end for _, end in spans]
        surfaces = [text[start:end] for text, (start, end) in zip(texts, spans)]
        if len(set(surfaces)) > 1:
            locations.append(VariantLocation((index,), group(surfaces), spans))
    return locations


def group(surfaces: Sequence[str]) -> tuple[Reading, ...]:
    """The readings, witnesses with the same text together, the base witness's first."""
    witnesses: dict[str, list[int]] = {}
    for witness, surface in enumerate(surfaces):
        witnesses.setdefault(surface, []).append(witness)
    return tuple(Reading(text, tuple(ws)) for text, ws in witnesses.items())
