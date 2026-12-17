"""The one public entry point: a collated edition in, a proposed critical edition out."""

from __future__ import annotations

from typing import Sequence

from .edition import apply_proposals
from .reader import Cell, read_locations, validate
from .result import CriticalEdition, Note, NoteReading, VersionStamp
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
    weighed = [weigh(location, sigla, weighers) for location in locations]
    proposals = [location.readings[w.chosen].text for location, w in zip(locations, weighed)]
    text, spans = apply_proposals(texts[0], locations, proposals)
    notes = tuple(
        Note(
            rows=location.rows,
            start=start,
            end=end,
            readings=tuple(
                NoteReading(r.text, tuple(sigla[w] for w in r.witnesses), i == result.chosen, result.scores[i])
                for i, r in enumerate(location.readings)
            ),
            tag=result.tag,
            weighing=result.weighing,
        )
        for location, result, (start, end) in zip(locations, weighed, spans)
    )
    stamp = VersionStamp(
        bocritic=package_version("bocritic"),
        boortho=package_version("boortho"),
        taxonomy=TAXONOMY_VERSION,
        models=(),
    )
    return CriticalEdition(stamp=stamp, sigla=tuple(sigla), base=0, text=text, notes=notes)
