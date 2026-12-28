"""Word pairs the caller adds to what BoOrtho has (ADR 0012)."""

from __future__ import annotations

from collections.abc import Iterable

from .segments import TSHEG_RE


class WordLists:
    """Abbreviations and compounds the caller knows, as ``(written out, contracted)`` pairs:
    ``("ཐམས་ཅད", "ཐཾད")``, ``("རྣམ་པར་ཐར་པ", "རྣམ་ཐར")``.

    They only tell the classifier how two readings differ. They don't settle a location: BoCritic's
    rules go by BoOrtho's entries alone (ADR 0002).
    """

    def __init__(
        self, abbreviations: Iterable[tuple[str, str]] = (), compounds: Iterable[tuple[str, str]] = ()
    ) -> None:
        self._abbreviations = frozenset(frozenset(map(_letters, pair)) for pair in abbreviations)
        table: dict[tuple[str, ...], list[tuple[str, ...]]] = {}
        for written_out, contracted in compounds:
            table.setdefault(_syllables(contracted), []).append(_syllables(written_out))
        self._compounds = {contracted: tuple(forms) for contracted, forms in table.items()}

    def abbreviates(self, x: str, y: str) -> bool:
        """Whether one of ``x`` and ``y`` (without tshegs) is listed as an abbreviation of the other."""
        return frozenset((x, y)) in self._abbreviations

    def written_out(self, contracted: tuple[str, ...]) -> tuple[tuple[str, ...], ...]:
        """The written-out forms listed for a compound, all as syllables."""
        return self._compounds.get(contracted, ())


def _letters(word: str) -> str:
    return TSHEG_RE.sub("", word).replace(" ", "")


def _syllables(word: str) -> tuple[str, ...]:
    return tuple(s for s in TSHEG_RE.split(word.strip()) if s)


NO_LISTS = WordLists()
