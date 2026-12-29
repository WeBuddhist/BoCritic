"""The difference classes: one closed taxonomy, ranked from least to most substantive.

Carried over from pydurma-ui's classifier (``pydurma_ui/collation/classify.py``, core-13, MIT),
without its ``regularised`` class (an editor's rules; BoCritic's resolution tags say which rule
settled a location), with ``variant_spelling`` and ``archaic`` from BoOrtho's lexicons, and with
``sanskrit`` from botok's Sanskrit marking. A
class's rank is its position in ``CLASSES``: a new class is ranked by inserting it where it
belongs, and ``TAXONOMY_VERSION`` (``version.py``) is bumped. Each class is in a class group
(pydurma-ui's "family"; a family in BoCritic is a witness family).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

# (class, class group), least substantive first
CLASSES: tuple[tuple[str, str], ...] = (
    ("whitespace_linebreak", "surface"),
    ("graphical_unicode", "surface"),
    ("mark_0f35", "surface"),
    ("yig_mgo", "surface"),
    ("punctuation", "surface"),
    ("tsheg_merge_split", "surface"),
    ("garbage_nontibetan", "ocr"),
    ("pa_ba", "ocr"),
    ("visual_ocr_confusion", "ocr"),
    ("abbreviation", "ocr"),  # bsdus yig; BoOrtho's lexicon, or two merged syllables
    ("variant_spelling", "ocr"),  # two accepted spellings (BoOrtho); unlike a homophone, not an error
    ("archaic", "ocr"),  # an older spelling and its modern form (BoOrtho)
    ("stacking", "ocr"),  # Sanskrit stacked / split, or a long vowel written short
    ("sanskrit", "ocr"),  # transliterations of the same Sanskrit (botok marks one as Sanskrit)
    ("compound", "syntax"),
    ("case_marker/allomorph", "syntax"),
    ("homophone_strict", "ocr"),
    ("homophone", "ocr"),
    ("prefix", "ocr"),
    ("verb_form", "syntax"),
    ("verb_transitivity", "syntax"),
    ("case_marker/change", "syntax"),
    ("reordering", "structural"),
    ("insertion", "structural"),
    ("deletion", "structural"),
    ("unfolded_1to1", "residual"),
    ("divergent", "residual"),
)
RANK = {key: rank for rank, (key, _) in enumerate(CLASSES)}
CLASS_GROUP = dict(CLASSES)

# Classes that make a reading a punctuation difference (the same once shad, tsheg and head
# marks are set aside) or a formatting difference (the same once spaces and line breaks are).
PUNCTUATION = frozenset({"graphical_unicode", "mark_0f35", "yig_mgo", "punctuation", "tsheg_merge_split"})
FORMATTING = frozenset({"whitespace_linebreak"})
TYPOGRAPHY = PUNCTUATION | FORMATTING


# Spellings of the same sounds, told apart by the context and not by how many witnesses have them.
HOMOPHONE = frozenset({"homophone_strict", "homophone"})
# What a homophone may be as well. Not two forms of a verb (སྒྲུབ / བསྒྲུབ): there the choice is one
# of tense or meaning, not of spelling.
_ALSO_HOMOPHONE = HOMOPHONE | TYPOGRAPHY | {"visual_ocr_confusion"}


def homophones_only(classes: Sequence[tuple[str, ...]]) -> bool:
    """Whether every reading but the base's (each reading's classes, base first) is a homophone of it
    and nothing more: no other form of the verb, no syllable added or left out, no other particle."""
    return len(classes) > 1 and all(HOMOPHONE & set(cs) and set(cs) <= _ALSO_HOMOPHONE for cs in classes[1:])


def typography_only(classes: Sequence[tuple[str, ...]]) -> bool:
    """Whether every reading but the base's (each reading's classes, base first) differs from it only
    in punctuation or formatting."""
    return all(cs and set(cs) <= TYPOGRAPHY for cs in classes[1:])


def ranked(classes: Iterable[str]) -> tuple[str, ...]:
    """The classes, each once, least substantive first: the last one is the most substantive."""
    return tuple(sorted(set(classes), key=RANK.__getitem__))


def most_substantive(classes: Iterable[str]) -> str | None:
    """The most substantive of the classes, ``None`` if there are none."""
    return max(classes, key=RANK.__getitem__, default=None)
