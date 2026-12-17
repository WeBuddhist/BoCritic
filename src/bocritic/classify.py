"""Classifier: the difference classes of a reading against the base witness's reading.

Carried over from pydurma-ui's classifier (``pydurma_ui/collation/classify.py``, core-13, MIT),
starting with its surface layer: characters are set aside layer by layer, cumulatively, and the
first layer after which the two readings are equal is the class. The other classes come later.
"""

from __future__ import annotations

import re

from .segments import HEAD_MARK_RE, PUNCTUATION_RE, TSHEG_RE

_WHITESPACE_RE = re.compile(r"\s+")


def _graphical(s: str) -> str:
    """The tsheg and shad forms that look the same: ༌ is ་, ༎ is །།.

    Only the part of Pydurma's ``normalize_graphical`` about tsheg and shad so far; the rest of
    its Unicode and graphical normalisation comes with the other classes.
    """
    return s.replace("\u0f0c", "\u0f0b").replace("\u0f0e", "\u0f0d\u0f0d")


_SURFACE_LAYERS = [
    ("graphical_unicode", _graphical),
    ("whitespace_linebreak", lambda s: _WHITESPACE_RE.sub("", s)),
    ("punctuation", lambda s: PUNCTUATION_RE.sub("", s)),
    ("tsheg_merge_split", lambda s: TSHEG_RE.sub("", s)),
]

# Classes that make a reading a punctuation difference (the same once shad, tsheg and head
# marks are set aside) or a formatting difference (the same once spaces and line breaks are).
PUNCTUATION = frozenset({"graphical_unicode", "yig_mgo", "punctuation", "tsheg_merge_split"})
FORMATTING = frozenset({"whitespace_linebreak"})
TYPOGRAPHY = PUNCTUATION | FORMATTING


def classify(base: str, other: str) -> tuple[str, ...]:
    """The classes of ``other`` against ``base``, least to most substantive; ``()`` if none found."""
    if base == other:
        return ()
    surface = _surface(base, other)
    return (surface,) if surface else ()


def _surface(a: str, b: str) -> str | None:
    for key, strip in _SURFACE_LAYERS:
        before = a, b
        a, b = strip(a), strip(b)
        if a == b:
            if key == "punctuation" and HEAD_MARK_RE.findall(before[0]) != HEAD_MARK_RE.findall(before[1]):
                return "yig_mgo"
            return key
    return None

