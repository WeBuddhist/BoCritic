"""Unicode and graphical normalisation of Tibetan, for telling readings apart that look the same.

Copied, not imported (ADR 0005), from buda-base Pydurma's ``pydurma/bo/normalizer_bo.py``
(``normalize_unicode``, ``normalize_graphical`` and what they use; commit 7171daf, MIT,
Copyright (c) 2023 OpenPecha), as pydurma-ui's classifier applies them.
"""

from __future__ import annotations

import re
from enum import Enum
from functools import lru_cache


class _Cats(Enum):
    Other = 0
    Base = 1
    Subscript = 2
    BottomVowel = 3
    BottomMark = 4
    TopVowel = 5
    TopMark = 6
    RightMark = 7


_CATEGORIES = (
    [_Cats.Other]  # 0F00
    + [_Cats.Base]  # 0F01, often followed by 0f083
    + [_Cats.Other] * 22  # 0F02-0F17
    + [_Cats.BottomVowel] * 2  # 0F18-0F19
    + [_Cats.Other] * 6  # 0F1A-0F1F
    + [_Cats.Base] * 20  # 0F20-0F33, numbers can be followed by 0f18, 0f19 or exceptionally by vowels
    + [_Cats.Other]  # 0F34
    + [_Cats.BottomMark]  # 0F35
    + [_Cats.Other]  # 0F36
    + [_Cats.BottomMark]  # OF37
    + [_Cats.Other]  # 0F38
    + [_Cats.Subscript]  # 0F39, kind of cheating but works
    + [_Cats.Other] * 4  # 0F3A-0F3D
    + [_Cats.RightMark]  # 0F3E
    + [_Cats.Other]  # 0F3F, not quite sure
    + [_Cats.Base] * 45  # 0F40-0F6C
    + [_Cats.Other] * 4  # 0F6D-0F70
    + [_Cats.BottomVowel]  # 0F71
    + [_Cats.TopVowel]  # 0F72
    + [_Cats.TopVowel]  # 0F73
    + [_Cats.BottomVowel] * 2  # 0F74-0F75
    + [_Cats.TopVowel] * 8  # 0F76-0F7D
    + [_Cats.TopMark]  # 0F7E
    + [_Cats.RightMark]  # 0F7F
    + [_Cats.TopVowel] * 2  # 0F80-0F81
    + [_Cats.TopMark] * 2  # 0F82-0F83
    + [_Cats.BottomMark]  # 0F84
    + [_Cats.Other]  # 0F85
    + [_Cats.TopMark] * 2  # 0F86-0F87
    + [_Cats.Base] * 2  # 0F88-0F89
    + [_Cats.Base]  # 0F8A always followed by 0f82 (required by the Unicode spec)
    + [_Cats.Other]  # 0F8B
    + [_Cats.Base]  # 0F8C
    + [_Cats.Subscript] * 48  # 0F8D-0FBC
)


def _charcat(c: str) -> _Cats:
    o = ord(c)
    if 0x0F00 <= o <= 0x0FBC:
        return _CATEGORIES[o - 0x0F00]
    return _Cats.Other


def _unicode_reorder(txt: str) -> str:
    """Each stack's characters in their canonical order, after SIL's Tibetan reordering:
    https://docs.microsoft.com/en-us/typography/script-development/tibetan#reor"""
    charcats = [_charcat(c) for c in txt]
    i = 0
    res = []
    while i < len(charcats):
        if charcats[i] != _Cats.Base:
            res.append(txt[i])
            i += 1
            continue
        j = i + 1
        while j < len(charcats) and charcats[j].value > _Cats.Base.value:
            j += 1
        newindices = sorted(range(i, j), key=lambda e: (charcats[e].value, e))
        res.append("".join(txt[n] for n in newindices))
        i = j
    return "".join(res)


_DECOMPOSITIONS = [
    # deprecated or discouraged characters
    ("ཱི", "ཱི"),
    ("ཱུ", "ཱུ"),
    ("ཷ", "ྲཱྀ"),
    ("ཹ", "ླཱྀ"),
    ("ཱྀ", "ཱྀ"),
    # NFD
    ("གྷ", "གྷ"),
    ("ཌྷ", "ཌྷ"),
    ("དྷ", "དྷ"),
    ("བྷ", "བྷ"),
    ("ཛྷ", "ཛྷ"),
    ("ཀྵ", "ཀྵ"),
    ("ྲྀ", "ྲྀ"),
    ("ླྀ", "ླྀ"),
    ("ྒྷ", "ྒྷ"),
    ("ྜྷ", "ྜྷ"),
    ("ྡྷ", "ྡྷ"),
    ("ྦྷ", "ྦྷ"),
    ("ྫྷ", "ྫྷ"),
    ("ྐྵ", "ྐྵ"),
    # 0f00 is not marked as a composed character in Unicode, a mistake that cannot be changed
    ("ༀ", "ཨོཾ"),
    # ra doesn't become a small rago before nya or la, so 0f65 looks the same there
    ("ཥྙ", "རྙ"),
    ("ཥླ", "རླ"),
]


def _normalize_unicode(s: str) -> str:
    for composed, decomposed in _DECOMPOSITIONS:
        s = s.replace(composed, decomposed)
    s = _unicode_reorder(s)
    if s and ("ཱ" <= s[0] <= "྄" or "ྐ" <= s[0] <= "ྼ"):
        s = s[1:]  # a vowel or a subjoined letter cannot start a token
    return s


def _normalize_graphical(s: str) -> str:
    """Characters and sequences with the same graphical representation."""
    s = s.replace("༌", "་")  # no graphical distinction between 0f0b and 0f0c
    s = s.replace("༎", "།།")  # double shad is just two shad
    # the distinction between 0f38 and 0f27 is semantic but rarely distinguished graphically
    s = s.replace("༸", "༧")
    s = s.replace("ེེ", "ཻ")
    s = s.replace("ོོ", "ཽ")
    # 0f71 and 0fb0 are often ambiguous in the sources: no 0f71 in the middle of stacks, only 0fb0,
    # and no 0fb0 at the end of stacks, only 0f71
    s = re.sub(r"[ཱ]([ྍ-ྫྷྮྰླ-ྼ])", "ྰ\\1", s)
    s = re.sub(r"[ྰ]([^ྍ-ྫྷྮྰླ-ྼ]|$)", "ཱ\\1", s)
    return s


@lru_cache(maxsize=65536)
def graphical(s: str) -> str:
    """``s`` with its Unicode and graphical variants normalised (precomposed vowels decomposed,
    stacks reordered, ༌ as ་, ༎ as །།...)."""
    if not s:
        return s
    return _normalize_graphical(_normalize_unicode(s))
