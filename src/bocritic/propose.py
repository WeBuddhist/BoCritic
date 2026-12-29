"""The main entry point: a collated edition in, a proposed critical edition out."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .byt5_scorer import ByT5Weigher
from .classification import classify_all, place
from .collation import Collation
from .edition import apply_proposals
from .families import Families, group_families
from .kenlm_scorer import KenlmWeigher
from .policy import Policy
from .reader import VariantLocation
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
from .scheduler import InSegment, weigh_left_to_right
from .scoring import Models, Scorer, load
from .segments import Segments
from .taxonomy import homophones_only
from .timing import stage
from .validity import ValidityWeigher
from .version import TAXONOMY_VERSION, package_version
from .weigher import RelativeWeigher, Weighed, weigh
from .word_lists import NO_LISTS


def propose_edition(collation: Collation, models: Models | None = None, policy: Policy = Policy()) -> CriticalEdition:
    """Propose a critical edition from a collated edition.

    ``models`` gives the language models to weigh with; without them, weighing runs on support
    and syllable validity. ``policy`` says how much each weigher counts and when a proposal is
    tagged for review.
    """
    texts, sigla, locations = collation.texts, collation.sigla, collation.locations
    scorers = load(models)
    weighers: list[RelativeWeigher] = [ValidityWeigher()]
    if "kenlm" in scorers:
        weighers.append(KenlmWeigher(scorers["kenlm"]))
    if "byt5" in scorers:
        endorses = models.byt5_endorse if models is not None else False
        weighers.append(ByT5Weigher(scorers["byt5"], endorses=endorses))  # type: ignore[arg-type]
    with stage("reading"):
        segments = Segments(texts[0])
        around = [segments.context(*location.base_span) for location in locations]
    with stage("classification"):
        differences, lexicons = classify_all(place(collation, NO_LISTS))
        classes = [[d.classes for d in ds] for ds in differences]
    with stage("families"):
        families = group_families(locations, classes, len(sigla))
    situations = [
        Situation(location, cs, families, left, right, lexicons)
        for location, cs, (left, right) in zip(locations, classes, around)
    ]
    settled = _settle(situations, segments, families, sigla, weighers, policy)
    with stage("edition"):
        return _edition(texts, sigla, scorers, locations, classes, families, settled, policy)


def _edition(
    texts: Sequence[str],
    sigla: Sequence[str],
    scorers: dict[str, Scorer],
    locations: Sequence[VariantLocation],
    classes: list[list[tuple[str, ...]]],
    families: Families,
    settled: list[_Settled],
    policy: Policy,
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
        policy=policy,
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


def _settle(
    situations: Sequence[Situation],
    segments: Segments,
    families: Families,
    sigla: Sequence[str],
    weighers: Sequence[RelativeWeigher],
    policy: Policy,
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
    alike = [homophones_only(situation.classes) for situation in situations]
    weighed: dict[int, Weighed] = {}

    def propose_wave(wave: Sequence[InSegment]) -> list[str]:
        contexts = [(s.left, s.right) for s in wave]
        results = weigh(
            [locations[s.index] for s in wave],
            contexts,
            sigla,
            weighers,
            families,
            policy,
            [alike[s.index] for s in wave],
        )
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
