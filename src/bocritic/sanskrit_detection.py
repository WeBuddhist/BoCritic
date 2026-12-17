"""Sanskrit differences: readings that transliterate the same Sanskrit differently.

A pair of readings is a Sanskrit difference when botok marks a word where they differ, in either
reading read in place in the base witness's segment, as Sanskrit transliteration (``Token.skrt``),
and the classifier found only letter changes that transliterations
differ by (stacked or split, a long vowel written short, look-alike or same-sounding letters,
one syllable for another) besides typography. botok also marks words for ཾ and ༹ alone, which
Tibetan abbreviations use as well (ཐཾད for ཐམས་ཅད, ཀུན༹ང); those marks do not count here, and
BoOrtho's classes (an abbreviation it knows) are never taken for Sanskrit.
"""

from __future__ import annotations

import contextlib
import io
import os
import warnings
from functools import lru_cache

from .taxonomy import TYPOGRAPHY, ranked
from .words import tokenizer

SANSKRIT = "sanskrit"
# Letter changes a different transliteration of the same Sanskrit shows.
TRANSLITERATION = frozenset(
    {"pa_ba", "visual_ocr_confusion", "stacking", "homophone_strict", "homophone", "prefix", "unfolded_1to1"}
)
# What botok marks that Tibetan abbreviations write too: ཾ for མ, ༹ for a syllable left out (read
# here as a syllable break, which keeps the offsets).
_ABBREVIATION_MARKS = str.maketrans({"ཾ": "མ", "༹": "་"})


def sanskrit_classes(left: str, base: str, reading: str, right: str, classes: tuple[str, ...]) -> tuple[str, ...]:
    """``classes`` (``reading``'s against ``base``), as a Sanskrit difference if it is one: the
    letter changes become ``sanskrit``, a stacking difference staying one too."""
    letters = set(classes) - TYPOGRAPHY
    if not letters or not letters <= TRANSLITERATION:
        return classes
    same_start = len(os.path.commonprefix([base, reading]))
    same_end = len(os.path.commonprefix([base[same_start:][::-1], reading[same_start:][::-1]]))
    if not any(is_sanskrit(left, text, right, same_start, len(text) - same_end) for text in (base, reading)):
        return classes
    return ranked({SANSKRIT, *(set(classes) - (TRANSLITERATION - {"stacking"}))})


def is_sanskrit(left: str, reading: str, right: str, start: int, end: int) -> bool:
    """Whether botok marks a word overlapping ``reading[start:end]`` (the word at ``start`` if that
    is empty), with ``reading`` placed between ``left`` and ``right``, as Sanskrit (ཾ and ༹ set
    aside)."""
    if not reading.strip():
        return False
    start, end = len(left) + start, len(left) + max(end, start + 1)
    words = _words((left + reading + right).translate(_ABBREVIATION_MARKS))
    return any(skrt and s < end and start < e for s, e, skrt in words)


@lru_cache(maxsize=65536)
def _words(text: str) -> tuple[tuple[int, int, bool], ...]:
    """botok's words in ``text``: start, end and whether it marks the word as Sanskrit."""
    with warnings.catch_warnings(), contextlib.redirect_stdout(io.StringIO()):  # botok's notices
        warnings.simplefilter("ignore")
        tokens = tokenizer().tokenize(text, split_affixes=False)
    return tuple((t.start, t.start + t.len, bool(t.skrt)) for t in tokens)
