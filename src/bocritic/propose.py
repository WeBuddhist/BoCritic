"""The one public entry point: a collated edition in, a proposed critical edition out."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .byt5_scorer import ByT5Weigher
from .classify import classify
from .edition import apply_proposals
from .families import Families, group_families
from .kenlm_scorer import KenlmWeigher
from .lexicons import Lexicons
from .reader import Cell, VariantLocation, read_locations, validate
from .result import (
    CriticalEdition,
    Note,
    NoteReading,
    ReadingScore,
    ResolutionTag,
    RuleTried,
    RuleUse,
    VersionStamp,
    Weighing,
)
from .rules import Resolved, Situation, resolve
from .sanskrit_detection import sanskrit_classes
from .scheduler import InSegment, weigh_left_to_right
from .scoring import Models, Scorer, load
from .segments import Segments
from .taxonomy import ranked, typography_only
from .timing import stage
from .validity import ValidityWeigher
from .version import TAXONOMY_VERSION, package_version
from .weigher import RelativeWeigher, Weighed, weigh


def propose_edition(
    matrix: Sequence[Sequence[Cell]],
    texts: Sequence[str],
    sigla: Sequence[str],
    models: Models | None = None,
) -> CriticalEdition:
    """Propose a critical edition from Pydurma's post-processed token matrix.

    ``matrix`` rows hold one cell per witness, ``(start, end, position_increment,
    normalized_string)`` or ``None``; ``texts`` and ``sigla`` are the witnesses' original
    texts and sigla, base witness first (column 0). ``models`` gives the language models to
    weigh with; without them, weighing runs on support and syllable validity.
    """
    with stage("reading"):
        validate(matrix, texts, sigla)
    scorers = load(models)
    weighers: list[RelativeWeigher] = [ValidityWeigher()]
    if "kenlm" in scorers:
        weighers.append(KenlmWeigher(scorers["kenlm"]))
    if "byt5" in scorers:
        endorses = models.byt5_endorse if models is not None else False
        weighers.append(ByT5Weigher(scorers["byt5"], endorses=endorses))  # type: ignore[arg-type]
    with stage("reading"):
        locations = read_locations(matrix, texts)
        segments = Segments(texts[0])
        around = [_around(location, segments) for location in locations]
    with stage("classification"):
        surface = [_surface_classes(location) for location in locations]
        lexicons = Lexicons(
            (left, reading.text, right)
            for location, (left, right), cs in zip(locations, around, surface)
            if not typography_only(cs)
            for reading in location.readings
        )
        classes = [_classes(location, cs, lexicons, *lr) for location, cs, lr in zip(locations, surface, around)]
    with stage("families"):
        families = group_families(locations, classes, len(sigla))
    situations = [
        Situation(location, cs, families, left, right, lexicons)
        for location, cs, (left, right) in zip(locations, classes, around)
    ]
    settled = _settle(situations, segments, families, sigla, weighers)
    with stage("edition"):
        return _edition(texts, sigla, scorers, locations, classes, families, settled)


def _edition(
    texts: Sequence[str],
    sigla: Sequence[str],
    scorers: dict[str, Scorer],
    locations: list[VariantLocation],
    classes: list[list[tuple[str, ...]]],
    families: Families,
    settled: list[_Settled],
) -> CriticalEdition:
    """The critical text with each location's proposal in place, its notes and version stamp."""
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
                    support=families.support(r.witnesses),
                )
                for i, (r, reading_classes) in enumerate(zip(location.readings, location_classes))
            ),
            tag=result.tag,
            weighing=result.weighing,
            rules_used=result.used,
            rules_tried=result.tried,
        )
        for location, location_classes, result, (start, end) in zip(locations, classes, settled, spans)
    )
    stamp = VersionStamp(
        bocritic=package_version("bocritic"),
        boortho=package_version("boortho"),
        taxonomy=TAXONOMY_VERSION,
        models=tuple(f"{name}:{scorer.model}" for name, scorer in scorers.items()),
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
    used: tuple[RuleUse, ...] = ()
    tried: tuple[RuleTried, ...] = ()


def _around(location: VariantLocation, segments: Segments) -> tuple[str, str]:
    """The base witness's segment around a location: the text before it and after it."""
    start, end = location.base_span
    segment_start, segment_end = segments.around(start, end)
    return segments.text[segment_start:start], segments.text[end:segment_end]


def _surface_classes(location: VariantLocation) -> list[tuple[str, ...]]:
    """Each reading's classes against the base witness's reading, by the classifier alone."""
    base = location.readings[0].text
    return [classify(base, reading.text) for reading in location.readings]


def _classes(
    location: VariantLocation, classes: list[tuple[str, ...]], lexicons: Lexicons, left: str, right: str
) -> list[tuple[str, ...]]:
    """The classifier's classes, with BoOrtho's where it maps one reading's word onto the base's or
    the base's onto the reading's: BoOrtho's alone (and typography) when that explains the whole
    difference, added to the classifier's when something else differs too; and ``sanskrit`` for
    different transliterations of the same Sanskrit."""
    if typography_only(classes):
        return classes
    base = location.readings[0].text
    out = [classes[0]]
    for reading, cs in zip(location.readings[1:], classes[1:]):
        relation = lexicons.relation(left, base, reading.text, right)
        if relation.kinds and relation.explained:
            cs = ranked(relation.kinds | set(relation.typography))
        elif relation.kinds:
            cs = ranked({*cs, *relation.kinds})
        out.append(sanskrit_classes(left, base, reading.text, right, cs))
    return out


def _settle(
    situations: Sequence[Situation],
    segments: Segments,
    families: Families,
    sigla: Sequence[str],
    weighers: Sequence[RelativeWeigher],
) -> list[_Settled]:
    """Rules settle the locations they can choose at; the rest are weighed segment by segment,
    left to right, next to the rules' proposals and the earlier weighed ones (ADR 0007). A weighed
    note keeps the rules that applied and why they could not choose."""
    with stage("rules"):
        resolutions = [resolve(situation) for situation in situations]
    locations = [situation.location for situation in situations]
    proposals = [
        location.readings[r.chosen].text if isinstance(r, Resolved) else None
        for location, r in zip(locations, resolutions)
    ]
    weighed: dict[int, Weighed] = {}

    def propose_wave(wave: Sequence[InSegment]) -> list[str]:
        contexts = [(s.left, s.right) for s in wave]
        results = weigh([locations[s.index] for s in wave], contexts, sigla, weighers, families)
        weighed.update((s.index, result) for s, result in zip(wave, results))
        return [locations[s.index].readings[result.chosen].text for s, result in zip(wave, results)]

    with stage("weighing"):
        weigh_left_to_right(locations, proposals, segments, propose_wave)
    settled = []
    for index, resolution in enumerate(resolutions):
        if isinstance(resolution, Resolved):
            settled.append(_Settled(resolution.chosen, resolution.tag, used=resolution.used))
        else:
            w = weighed[index]
            settled.append(_Settled(w.chosen, w.tag, w.weighing, w.scores, tried=resolution))
    return settled
