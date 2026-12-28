"""The full classification of variant locations: the classifier, BoOrtho's lexicons and Sanskrit.

``propose_edition`` classifies every location this way before it settles any. ``classify_collation``
gives the same on its own. ``classify_readings`` is for a caller that changes locations or readings
afterwards (a reviewer joins two locations, an editor's rule equates two spellings) and needs their
classes without the whole collation.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass, field, replace

from .classify import DEFAULT_SCRIPT, Difference, classify
from .collation import Collation
from .compounds import across_locations
from .lexicons import Lexicons, Relation
from .sanskrit_detection import sanskrit_classes
from .segments import Segments
from .taxonomy import TYPOGRAPHY, ranked, typography_only
from .word_lists import NO_LISTS, WordLists


def classify_collation(collation: Collation, lists: WordLists = NO_LISTS) -> list[list[Difference]]:
    """How each reading of each location differs from the base witness's (an empty ``Difference`` for the
    base's own). ``lists`` are abbreviations and compounds to know besides BoOrtho's."""
    return classify_all(place(collation, lists), lists)[0]


def classify_readings(
    base_text: str,
    locations: Sequence[tuple[tuple[int, int], Sequence[str]]],
    scripts: Sequence[Sequence[Collection[str]]] | None = None,
    lists: WordLists = NO_LISTS,
) -> list[list[Difference]]:
    """How each reading differs from the base reading, at locations given one by one.

    A location is ``((start, end), readings)``: its span in ``base_text`` and its readings, the base
    witness's first. The base reading is compared as given, so it need not be the text at the span.
    ``scripts`` gives, for each reading of each location, the scripts of the witnesses that have it
    (Uchen without it). Compounds are only found within a location: ``classify_collation`` also finds
    them across neighbouring ones. Pass all the locations at once: BoOrtho's lexicons are read again on
    every call.
    """
    segments = Segments(base_text)
    for (start, end), readings in locations:
        if not 0 <= start <= end <= len(base_text):
            raise ValueError(f"location ({start}, {end}) is outside the base text of {len(base_text)} characters")
        if not readings:
            raise ValueError(f"location ({start}, {end}) has no readings")
    if scripts is None:
        scripts = [[(DEFAULT_SCRIPT,)] * len(readings) for _, readings in locations]
    elif [len(s) for s in scripts] != [len(readings) for _, readings in locations]:
        raise ValueError("scripts must have one entry per reading of each location")
    placed = [
        Placed(*segments.context(*span), readings, [{*of[0], *s} for s in of])
        for (span, readings), of in zip(locations, scripts)
    ]
    return classify_all(placed, lists)[0]


@dataclass(frozen=True)
class Placed:
    """A location to classify: its readings, with the base witness's segment around it (``left``,
    ``right``) and, per reading, the scripts to compare it to the base's in. ``compounds`` has the
    readings that differ by a compound (``across_locations``), with what is left to compare."""

    left: str
    right: str
    readings: Sequence[str]
    scripts: Sequence[Collection[str]]
    compounds: dict[int, tuple[str, str]] = field(default_factory=dict)

    def compared(self, reading: int) -> tuple[str, str]:
        return self.compounds.get(reading, (self.readings[0], self.readings[reading]))


def place(collation: Collation, lists: WordLists) -> list[Placed]:
    segments = Segments(collation.texts[0]) if collation.locations else None
    compounds: dict[int, dict[int, tuple[str, str]]] = {}
    for (location, reading), rest in across_locations(collation.texts, collation.locations, lists).items():
        compounds.setdefault(location, {})[reading] = rest
    scripts = collation.scripts
    return [
        Placed(
            *segments.context(*location.base_span),
            [r.text for r in location.readings],
            [{scripts[0], *(scripts[w] for w in r.witnesses)} for r in location.readings],
            compounds.get(i, {}),
        )
        for i, location in enumerate(collation.locations)
        if segments is not None
    ]


def classify_all(placed: Sequence[Placed], lists: WordLists = NO_LISTS) -> tuple[list[list[Difference]], Lexicons]:
    """The differences at each location, and BoOrtho's matches on the readings, for the rules to use."""
    found = [
        [classify(*p.compared(i), scripts, lists) for i, scripts in enumerate(p.scripts)]  # the base's: none
        for p in placed
    ]
    typography = [not p.compounds and typography_only([d.classes for d in ds]) for p, ds in zip(placed, found)]
    lexicons = Lexicons(
        (p.left, text, p.right)
        for p, skip in zip(placed, typography)
        if not skip
        for text in {*p.readings, *(t for pair in p.compounds.values() for t in pair)}
    )
    return [
        ds if skip else [ds[0], *(_complete(p, i, d, lexicons) for i, d in enumerate(ds[1:], start=1))]
        for p, ds, skip in zip(placed, found, typography)
    ], lexicons


def _complete(p: Placed, reading: int, found: Difference, lexicons: Lexicons) -> Difference:
    """The classifier's ``found``, with BoOrtho's classes where it maps one reading's word onto the base's
    or the base's onto the reading's: BoOrtho's alone (and typography) when that explains the whole
    difference, added to the classifier's when something else differs too; ``sanskrit`` for different
    transliterations of the same Sanskrit; and ``compound`` for one found across locations."""
    base, text = p.compared(reading)
    relation = lexicons.relation(p.left, base, text, p.right)
    classes, forms = found.classes, dict(found.forms)
    if relation.kinds and relation.explained:
        classes = ranked(relation.kinds | set(relation.typography))
    elif relation.kinds:
        classes = ranked({*classes, *relation.kinds})
    if (form := _abbreviation_form(relation)) and forms.setdefault("abbreviation", form) != form:
        del forms["abbreviation"]  # one abbreviation each way
    classes = sanskrit_classes(p.left, base, text, p.right, classes)
    if reading in p.compounds:  # typography next to a compound says nothing more
        classes = ranked({"compound", *(set(classes) - TYPOGRAPHY)})
    return replace(found, classes=classes, forms=tuple((c, f) for c, f in sorted(forms.items()) if c in classes))


def _abbreviation_form(relation: Relation) -> str | None:
    """The form the reading has where BoOrtho knows the abbreviation; ``None`` if there is none, or both."""
    expanded = any(lookup.kind == "abbreviation" for lookup in relation.onto)  # the base's is the short one
    contracted = any(lookup.kind == "abbreviation" for lookup in relation.back)
    return None if expanded == contracted else "expanded" if expanded else "contracted"
