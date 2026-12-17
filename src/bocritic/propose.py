"""The one public entry point: a collated edition in, a proposed critical edition out."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .classify import classify
from .edition import apply_proposals
from .families import Families, group_families
from .reader import Cell, VariantLocation, read_locations, validate
from .result import CriticalEdition, Note, NoteReading, ReadingScore, ResolutionTag, VersionStamp, Weighing
from .segments import Segments
from .taxonomy import TYPOGRAPHY
from .validity import ValidityWeigher
from .version import TAXONOMY_VERSION, package_version
from .weigher import RelativeWeigher, weigh


def propose_edition(
    matrix: Sequence[Sequence[Cell]], texts: Sequence[str], sigla: Sequence[str]
) -> CriticalEdition:
    """Propose a critical edition from Pydurma's post-processed token matrix.

    ``matrix`` rows hold one cell per witness, ``(start, end, position_increment,
    normalized_string)`` or ``None``; ``texts`` and ``sigla`` are the witnesses' original
    texts and sigla, base witness first (column 0).
    """
    validate(matrix, texts, sigla)
    weighers: list[RelativeWeigher] = [ValidityWeigher()]
    locations = read_locations(matrix, texts)
    classes = [_classes(location) for location in locations]
    families = group_families(locations, classes, len(sigla))
    segments = Segments(texts[0])
    settled = [
        _settle(location, cs, sigla, weighers, families, segments) for location, cs in zip(locations, classes)
    ]
    proposals = [location.readings[s.chosen].text for location, s in zip(locations, settled)]
    text, spans = apply_proposals(texts[0], locations, proposals)
    notes = tuple(
        Note(
            rows=location.rows,
            start=start,
            end=end,
            readings=tuple(
                NoteReading(
                    text=r.text,
                    sigla=tuple(sigla[w] for w in r.witnesses),
                    classes=reading_classes,
                    chosen=i == result.chosen,
                    score=result.scores[i] if result.scores else None,
                )
                for i, (r, reading_classes) in enumerate(zip(location.readings, location_classes))
            ),
            tag=result.tag,
            weighing=result.weighing,
        )
        for location, location_classes, result, (start, end) in zip(locations, classes, settled, spans)
    )
    stamp = VersionStamp(
        bocritic=package_version("bocritic"),
        boortho=package_version("boortho"),
        taxonomy=TAXONOMY_VERSION,
        models=(),
    )
    return CriticalEdition(
        stamp=stamp,
        sigla=tuple(sigla),
        base=0,
        families=tuple(tuple(sigla[w] for w in f) for f in families.members),
        text=text,
        notes=notes,
    )


@dataclass(frozen=True)
class _Settled:
    chosen: int
    tag: ResolutionTag
    weighing: Weighing | None = None
    scores: tuple[ReadingScore, ...] = ()


def _classes(location: VariantLocation) -> list[tuple[str, ...]]:
    base = location.readings[0].text
    return [classify(base, reading.text) for reading in location.readings]


def _settle(
    location: VariantLocation,
    classes: list[tuple[str, ...]],
    sigla: Sequence[str],
    weighers: Sequence[RelativeWeigher],
    families: Families,
    segments: Segments,
) -> _Settled:
    """Punctuation and formatting differences keep the base text; the rest is weighed in the
    base witness's segment around it (the segment scheduler will apply earlier proposals)."""
    if all(cs and set(cs) <= TYPOGRAPHY for cs in classes[1:]):
        return _Settled(0, ResolutionTag.RULE_TYPOGRAPHY)
    start, end = location.base_span
    segment_start, segment_end = segments.around(start, end)
    left, right = segments.text[segment_start:start], segments.text[end:segment_end]
    weighed = weigh(location, sigla, weighers, families, left, right)
    return _Settled(weighed.chosen, weighed.tag, weighed.weighing, weighed.scores)
