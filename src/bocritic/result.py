"""The result of a run: the critical edition and a note at every variant location."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NoteReading:
    text: str
    sigla: tuple[str, ...]
    chosen: bool


@dataclass(frozen=True)
class Note:
    rows: tuple[int, ...]
    start: int
    end: int
    readings: tuple[NoteReading, ...]


@dataclass(frozen=True)
class CriticalEdition:
    text: str
    notes: tuple[Note, ...]
