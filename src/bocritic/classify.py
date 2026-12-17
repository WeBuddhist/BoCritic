"""Classifier: the difference classes of a reading against the base witness's reading.

Carried over from pydurma-ui's classifier (``pydurma_ui/collation/classify.py``, core-13, MIT),
starting with its surface layer: characters are set aside layer by layer, cumulatively, and the
first layer after which the two readings are equal is the class. The other classes come later.
"""

from __future__ import annotations

from .segments import PUNCTUATION_RE

_SURFACE_LAYERS = [
    ("punctuation", lambda s: PUNCTUATION_RE.sub("", s)),
]

# Classes that make a reading a punctuation difference (the same once shad, tsheg and head
# marks are set aside) or a formatting difference (the same once spaces and line breaks are).
PUNCTUATION = frozenset({"punctuation"})
FORMATTING: frozenset[str] = frozenset()
TYPOGRAPHY = PUNCTUATION | FORMATTING


def classify(base: str, other: str) -> tuple[str, ...]:
    """The classes of ``other`` against ``base``, least to most substantive; ``()`` if none found."""
    if base == other:
        return ()
    surface = _surface(base, other)
    return (surface,) if surface else ()


def _surface(a: str, b: str) -> str | None:
    for key, strip in _SURFACE_LAYERS:
        a, b = strip(a), strip(b)
        if a == b:
            return key
    return None

