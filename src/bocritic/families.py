"""Witness families: witnesses that agree so often that they are copies of one exemplar.

Carried over from pydurma-ui (``pydurma_ui/collation/decisions.py``, ``families`` and
``support``, MIT): agreement is counted over the variant locations, leaving out each witness's
lone readings (a copyist's or the OCR's own errors) and readings that differ from the base's
only in punctuation or formatting (they count as the base's). Witnesses are grouped by average
linkage while their agreement is at least ``FAMILY_AGREEMENT`` and more than ``MIN_FAMILIES``
families remain. A witness of its own is a family of one.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from .reader import VariantLocation
from .taxonomy import TYPOGRAPHY

FAMILY_AGREEMENT = 0.9  # witnesses agreeing this often are copies of one exemplar
MIN_FAMILIES = 3  # with fewer, two witnesses agreeing against the others may as well be the better ones


@dataclass(frozen=True)
class Families:
    """The run's witness families, each a tuple of witness columns, ordered by first column."""

    members: tuple[tuple[int, ...], ...]

    def votes(self, witnesses: Iterable[int]) -> float:
        """The share (0-1) of the votes of ``witnesses``: one per family, split among its members."""
        have = set(witnesses)
        return sum(len(have.intersection(f)) / len(f) for f in self.members) / len(self.members)

    def support(self, witnesses: Iterable[int]) -> float:
        """The share of the votes of ``witnesses`` in percent (0-100): a reading's support."""
        return 100 * self.votes(witnesses)

    def voting(self, witnesses: Iterable[int]) -> tuple[tuple[int, ...], ...]:
        """The families with at least one member among ``witnesses``."""
        have = set(witnesses)
        return tuple(f for f in self.members if have.intersection(f))


def tie_key(share: float) -> float:
    """A vote share, or a score made from one, rounded so that shares equal but for floating-point
    error compare equal: two readings with the same ``tie_key`` tie."""
    return round(share, 9)


def group_families(
    locations: Sequence[VariantLocation], classes: Sequence[Sequence[tuple[str, ...]]], width: int
) -> Families:
    """Group ``width`` witnesses into families; ``classes`` gives each location's reading classes."""
    same = [[0] * width for _ in range(width)]
    seen = [[0] * width for _ in range(width)]
    for location, location_classes in zip(locations, classes):
        group = _groups(location, location_classes)
        if set(group.values()) == {0}:
            continue
        sizes = Counter(group.values())
        kept = [w for w, g in group.items() if g == 0 or sizes[g] > 1]
        for i in kept:
            for j in kept:
                seen[i][j] += 1
                same[i][j] += group[i] == group[j]

    def agreement(a: list[int], b: list[int]) -> float:
        pairs = [(i, j) for i in a for j in b]
        return sum(same[i][j] / seen[i][j] if seen[i][j] else 0 for i, j in pairs) / len(pairs)

    clusters = [[w] for w in range(width)]
    while len(clusters) > MIN_FAMILIES:
        score, a, b = max(
            (agreement(clusters[a], clusters[b]), a, b)
            for a in range(len(clusters))
            for b in range(a + 1, len(clusters))
        )
        if score < FAMILY_AGREEMENT:
            break
        clusters[a] += clusters.pop(b)
    return Families(tuple(sorted(tuple(sorted(c)) for c in clusters)))


def _groups(location: VariantLocation, classes: Sequence[tuple[str, ...]]) -> dict[int, int]:
    """Witness -> its reading at ``location`` (0 for the base's, which punctuation and formatting
    differences count as)."""
    return {
        w: 0 if k == 0 or (cs and set(cs) <= TYPOGRAPHY) else k
        for k, (reading, cs) in enumerate(zip(location.readings, classes))
        for w in reading.witnesses
    }
