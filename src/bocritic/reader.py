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


@dataclass(frozen=True)
class Reading:
    """What a group of witnesses has at a variant location ('' for an omission)."""

    text: str
    witnesses: tuple[int, ...]


@dataclass(frozen=True)
class VariantLocation:
    rows: tuple[int, ...]
    readings: tuple[Reading, ...]  # the base witness's reading first
    base_span: tuple[int, int]  # where the base reading sits in the base text (empty at a gap)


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
    base_end = 0
    for index, row in enumerate(matrix):
        base_cell = row[0]
        base_span = (base_end, base_end) if base_cell is None else (base_cell[0], base_cell[1])
        base_end = base_span[1]
        surfaces = [_surface(cell, text) for cell, text in zip(row, texts)]
        if len(set(surfaces)) > 1:
            locations.append(VariantLocation((index,), _group(surfaces), base_span))
    return locations


def _surface(cell: Cell, text: str) -> str:
    if cell is None:
        return ""
    return text[cell[0] : cell[1]]


def _group(surfaces: list[str]) -> tuple[Reading, ...]:
    witnesses: dict[str, list[int]] = {}
    for witness, surface in enumerate(surfaces):
        witnesses.setdefault(surface, []).append(witness)
    return tuple(Reading(text, tuple(ws)) for text, ws in witnesses.items())
