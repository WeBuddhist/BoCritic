"""Segmenter: splits a text into segments, the stretches from one shad to the next.

A run of shads, with the spaces between them, closes a segment; ༴ closes a verse line like a
shad. The marks set aside for a punctuation difference are defined here too.
"""

from __future__ import annotations

import re

# Punctuation and head marks, as pydurma-ui's classifier sets them aside: head marks ༁-༊,
# shads །-༔, ༴, and the other marks that are not letters.
PUNCTUATION_RE = re.compile(r"[༁-༊།-༔༴༶༸༺-༽࿐-࿔࿙࿚]")
HEAD_MARK_RE = re.compile(r"[༁-༈]")
TSHEG_RE = re.compile(r"[་༌࿒]")
