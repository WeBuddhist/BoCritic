"""Segmenter: splits a text into segments, the stretches from one shad to the next.

A run of shads, with the spaces between them, closes a segment; ༴ closes a verse line like a
shad. The marks set aside for a punctuation difference are defined here too.
"""

from __future__ import annotations

import re
from bisect import bisect_right

# Punctuation and head marks, as pydurma-ui's classifier sets them aside: head marks ༁-༊,
# shads །-༔, ༴, and the other marks that are not letters.
PUNCTUATION_RE = re.compile(r"[༁-༊།-༔༴༶༸༺-༽࿐-࿔࿙࿚]")
HEAD_MARK_RE = re.compile(r"[༁-༈]")
TSHEG_RE = re.compile(r"[་༌࿒]")

# A run of shads with the spaces between them closes a segment; so does ༴, which closes a verse
# line (pydurma-ui's token pattern).
_CLOSER_RE = re.compile(r"[།-༒༔](?:\s*[།-༒༔])*|༴")


class Segments:
    """The segments of a text, as ``(start, end)`` spans that cover it in order.

    A segment ends with the run of shads (or the ༴) that closes it; what follows, spaces and
    head marks included, starts the next one. Text after the last shad is a segment of its own.
    """

    def __init__(self, text: str) -> None:
        self.text = text
        self.spans: list[tuple[int, int]] = []
        start = 0
        for closer in _CLOSER_RE.finditer(text):
            self.spans.append((start, closer.end()))
            start = closer.end()
        if start < len(text) or not self.spans:
            self.spans.append((start, len(text)))
        self._ends = [end for _, end in self.spans]

    def around(self, start: int, end: int) -> tuple[int, int]:
        """The stretch of whole segments around ``text[start:end]``: from the start of the segment
        holding its first character to the end of the one holding its last. An empty span at a
        boundary belongs to the segment it opens."""
        first = self._index(start)
        last = self._index(end - 1) if end > start else first
        return self.spans[first][0], self.spans[last][1]

    def context(self, start: int, end: int) -> tuple[str, str]:
        """The text of those segments before ``text[start:end]`` and after it."""
        segment_start, segment_end = self.around(start, end)
        return self.text[segment_start:start], self.text[end:segment_end]

    def _index(self, offset: int) -> int:
        return min(bisect_right(self._ends, offset), len(self.spans) - 1)
