"""The full classification of variant locations: the classifier, BoOrtho's lexicons and Sanskrit.

``propose_edition`` classifies every location this way before it settles any. ``classify_readings``
gives the same classes on their own, for a caller that changes locations or readings after a run (a
reviewer joins two locations, an editor's rule equates two spellings) and needs their classes without
a new edition.
"""

from __future__ import annotations

from collections.abc import Sequence

from .classify import classify
from .lexicons import Lexicons
from .sanskrit_detection import sanskrit_classes
from .segments import Segments
from .taxonomy import ranked, typography_only

Classes = list[tuple[str, ...]]  # each reading's, base first (``()`` for the base's)


def classify_readings(
    base_text: str, locations: Sequence[tuple[tuple[int, int], Sequence[str]]]
) -> list[list[tuple[str, ...]]]:
    """Each reading's difference classes against the base reading, least substantive first.

    A location is ``((start, end), readings)``: its span in ``base_text`` and its readings, the base
    witness's first. The base reading is compared as given, so it need not be the text at the span. The
    result has one list per location, one tuple per reading, ``()`` for a reading that is the same as the
    base's. Pass all the locations at once: BoOrtho's lexicons are read again on every call.
    """
    segments = Segments(base_text)
    for (start, end), readings in locations:
        if not 0 <= start <= end <= len(base_text):
            raise ValueError(f"location ({start}, {end}) is outside the base text of {len(base_text)} characters")
        if not readings:
            raise ValueError(f"location ({start}, {end}) has no readings")
    placed = []
    for span, readings in locations:
        left, right = segments.context(*span)
        placed.append((left, readings, right))
    return classify_all(placed)[0]


def classify_all(placed: Sequence[tuple[str, Sequence[str], str]]) -> tuple[list[Classes], Lexicons]:
    """The classes at each location, given as ``(left, readings, right)`` with the base witness's
    segment around it, and BoOrtho's matches on the readings, for the rules to use."""
    surface = [[classify(readings[0], reading) for reading in readings] for _, readings, _ in placed]
    lexicons = Lexicons(
        (left, reading, right)
        for (left, readings, right), classes in zip(placed, surface)
        if not typography_only(classes)
        for reading in readings
    )
    return [
        _classes(readings, cs, lexicons, left, right) for (left, readings, right), cs in zip(placed, surface)
    ], lexicons


def _classes(readings: Sequence[str], classes: Classes, lexicons: Lexicons, left: str, right: str) -> Classes:
    """The classifier's classes, with BoOrtho's where it maps one reading's word onto the base's or
    the base's onto the reading's: BoOrtho's alone (and typography) when that explains the whole
    difference, added to the classifier's when something else differs too; and ``sanskrit`` for
    different transliterations of the same Sanskrit."""
    if typography_only(classes):
        return classes
    base = readings[0]
    out = [classes[0]]
    for reading, cs in zip(readings[1:], classes[1:]):
        relation = lexicons.relation(left, base, reading, right)
        if relation.kinds and relation.explained:
            cs = ranked(relation.kinds | set(relation.typography))
        elif relation.kinds:
            cs = ranked({*cs, *relation.kinds})
        out.append(sanskrit_classes(left, base, reading, right, cs))
    return out
