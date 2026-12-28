"""The collated edition every step of BoCritic works on, whatever shape the collation came in."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .classify import DEFAULT_SCRIPT, SCRIPTS
from .locations import find_locations, validate_alignment
from .reader import Cell, Span, VariantLocation, read_locations, validate
from .timing import stage


@dataclass(frozen=True)
class Collation:
    """The witnesses' original texts and sigla, base witness first, and every variant location.

    Made from an alignment (``from_alignment``), whose differing rows BoCritic cuts into one location
    per change, or from Pydurma's post-processed matrix (``from_matrix``), which has already merged
    them. The first gives finer locations and is the one to prefer.

    ``scripts`` is each witness's script, ``uchen`` or ``ume``: letters that look alike differ between
    them. Without it, every witness is read as Uchen.
    """

    texts: tuple[str, ...]
    sigla: tuple[str, ...]
    locations: tuple[VariantLocation, ...]
    scripts: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        scripts = tuple(self.scripts) or (DEFAULT_SCRIPT,) * len(self.sigla)
        if len(scripts) != len(self.sigla):
            raise ValueError(f"{len(scripts)} scripts for {len(self.sigla)} witnesses")
        if unknown := set(scripts) - set(SCRIPTS):
            raise ValueError(f"unknown script {sorted(unknown)[0]!r}: a script is one of {', '.join(SCRIPTS)}")
        object.__setattr__(self, "scripts", scripts)

    @classmethod
    def from_alignment(
        cls,
        rows: Sequence[Sequence[Span | None]],
        texts: Sequence[str],
        sigla: Sequence[str],
        scripts: Sequence[str] = (),
    ) -> Collation:
        """Read an alignment: one row per aligned position, one ``(start, end)`` span or ``None`` per
        witness, base witness in column 0. The spans of a witness cover its whole text, in order."""
        with stage("reading"):
            validate_alignment(rows, texts, sigla)
            return cls(tuple(texts), tuple(sigla), tuple(find_locations(rows, texts)), tuple(scripts))

    @classmethod
    def from_matrix(
        cls,
        matrix: Sequence[Sequence[Cell]],
        texts: Sequence[str],
        sigla: Sequence[str],
        scripts: Sequence[str] = (),
    ) -> Collation:
        """Read Pydurma's post-processed token matrix: rows of ``(start, end, position_increment,
        normalized_string)`` or ``None``. Every differing row is one location."""
        with stage("reading"):
            validate(matrix, texts, sigla)
            return cls(tuple(texts), tuple(sigla), tuple(read_locations(matrix, texts)), tuple(scripts))
