"""Compounds written out in one witness and contracted in another (bsdus tshig): རྣམ་ཐར / རྣམ་པར་ཐར་པ,
གསོལ་འདེབས / གསོལ་བ་འདེབས་པ, ཀུན་བཟང / ཀུན་ཏུ་བཟང་པོ.

A reading writes out a compound of the other when it is the other with, inside one of its words
(``words.is_word``), a nominalizer, a genitive or a la don particle, and possibly a nominalizer right after
that word; or when the caller lists the pair (``WordLists``).

An alignment has the syllables a compound drops as separate small additions, so ``across_locations``
compares the witnesses over runs of neighbouring locations, with a few syllables around them. Carried over
from pydurma-ui (``pydurma_ui/collation/compounds.py``, MIT).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from difflib import SequenceMatcher

from .particles import particle_stems
from .reader import VariantLocation
from .verbs import verb_forms
from .word_lists import WordLists
from .words import MAX_WORD, is_word

# syllables a compound drops inside a word, and after it
_INSIDE = frozenset(
    {
        "པ",
        "བ",
        "པོ",
        "བོ",
        "མ",
        "མོ",
        "པར",
        "བར",
        "པའི",
        "བའི",
        "ཏུ",
        "དུ",
        "སུ",
        "རུ",
        "གི",
        "ཀྱི",
        "གྱི",
        "ཡི",
    }
)
_AFTER = frozenset({"པ", "བ", "པོ", "བོ", "མ", "མོ"})


def _compound_verb(x: str, y: str) -> bool:
    """Two spellings a written-out compound may have for its verb: forms of one verb, or with and
    without the prefix འ (གསོལ་འདེབས / གསོལ་བ་དེབས)."""
    verbs = verb_forms()
    return x.removeprefix("འ") == y.removeprefix("འ") or (x in verbs and verbs.get(x) == verbs.get(y))


def _is_word(keys: tuple[str, ...]) -> bool:
    """Whether the syllables are a word, its last syllable possibly with an attached particle (པའི)."""
    return is_word(keys) or any(is_word((*keys[:-1], stem)) for stem in particle_stems(keys[-1]))


def _expansion(short: list[str], long: list[str], lists: WordLists) -> set[int]:
    """The indices of the syllables of ``long`` that write out a compound of ``short`` (none if ``long``
    is not ``short`` with compounds written out): a nominalizer, a genitive or a la don particle inside
    one of its words, and possibly a nominalizer right after that word (རྣམ་ཐར / རྣམ་པར་ཐར་པ)."""
    if len(long) <= len(short):
        return set()
    position = [0] * len(short) + [len(long)]  # syllable of short -> its index in long
    inserted: dict[int, list[int]] = {}  # position in short -> the syllables of long added there
    keys = [s.removeprefix("འ") for s in short], [s.removeprefix("འ") for s in long]
    for op, i1, i2, j1, j2 in SequenceMatcher(None, *keys, autojunk=False).get_opcodes():
        if op == "insert":
            inserted[i1] = list(range(j1, j2))
        elif op == "delete" or (
            op == "replace" and not (i2 - i1 == j2 - j1 and all(map(_compound_verb, short[i1:i2], long[j1:j2])))
        ):
            return set()
        for k in range(i1, i2):
            position[k] = j1 + k - i1

    def repeated(j: int) -> bool:
        """Whether the syllable added at ``j`` repeats the start of one next to it, as a scribe or the OCR
        does (གཉིད་དུ་དུས, བར་བ་མ)."""
        return any(0 <= k < len(long) and k != j and long[k].startswith(long[j]) for k in (j - 1, j + 1))

    inserted = {i: js for i, js in inserted.items() if not any(map(repeated, js))}
    explained: set[int] = set()
    ends: set[int] = set()  # where a written-out word of short ends
    for a in range(len(short)):
        for b in range(a + 2, min(len(short), a + MAX_WORD) + 1):
            inside = [j for i in range(a + 1, b) for j in inserted.get(i, [])]
            if inside and all(long[j] in _INSIDE for j in inside) and _is_word(tuple(short[a:b])):
                explained.update(inside)
                ends.add(b)
            for written in lists.written_out(tuple(short[a:b])):
                at = position[a]
                if tuple(long[at : at + len(written)]) == written:
                    explained.update(set(range(at, at + len(written))) - set(position[a:b]))
    for b in ends:
        first = inserted.get(b, [])[:1]
        if first and long[first[0]] in _AFTER:
            explained.add(first[0])
    return explained


def is_whole_compound(a: list[str], b: list[str], lists: WordLists) -> bool:
    """Whether one of ``a`` and ``b`` is the other with compounds written out, and nothing else."""
    short, long = sorted((a, b), key=len)
    return len(short) < len(long) and len(_expansion(short, long, lists)) == len(long) - len(short)


# --- over neighbouring locations ---

AROUND = 4  # syllables compared on each side of a run of locations
GAP = 2  # syllables between two neighbouring locations, at most
MAX_CHANGE = 4  # syllables in a location of a run, at most

_Token = tuple[int, int, str]  # start, end, syllable
_SYLLABLE = re.compile("[ཀ-ྼ]+")
_STOP = re.compile("[༁-༊།-༔༴]")  # head marks, shads and ༴ (a verse end)


def across_locations(
    texts: Sequence[str], locations: Sequence[VariantLocation], lists: WordLists
) -> dict[tuple[int, int], tuple[str, str]]:
    """The readings that write out or contract a compound of the base witness's, compared over runs of
    neighbouring locations: (location, reading) -> the base's reading and that reading without the
    compound's syllables, which leaves what else differs."""
    found: dict[tuple[int, int], tuple[str, str]] = {}
    for run in _runs(texts, locations):
        windows = [_window(text, w, locations, run) for w, text in enumerate(texts)]
        base = [key for *_, key in windows[0]]
        for w in range(1, len(texts)):
            other = [key for *_, key in windows[w]]
            if other == base:
                continue
            side, explained = w, _expansion(base, other, lists)
            if not explained:
                side, explained = 0, _expansion(other, base, lists)
            for i in run if explained else ():
                start, end = locations[i].spans[side]
                extra = [windows[side][k] for k in sorted(explained) if start <= windows[side][k][0] < end]
                if not extra:
                    continue
                kept, cursor = "", start
                for s, e, _ in extra:
                    kept, cursor = kept + texts[side][cursor:s], e
                kept += texts[side][cursor:end]
                reading = next(r for r, x in enumerate(locations[i].readings) if w in x.witnesses)
                base_text, text = locations[i].readings[0].text, locations[i].readings[reading].text
                if is_whole_compound(_keys(base_text), _keys(text), lists):
                    rest = base_text, base_text  # its verb may change with it (གསོལ་འདེབས / གསོལ་བ་དེབས)
                else:
                    rest = (base_text, kept) if side else (kept, text)
                found.setdefault((i, reading), rest)
    return found


def _tokens(text: str, start: int, end: int) -> list[_Token]:
    return [(m.start(), m.end(), m[0]) for m in _SYLLABLE.finditer(text, start, end)]


def _keys(text: str) -> list[str]:
    return _SYLLABLE.findall(text)


def _runs(texts: Sequence[str], locations: Sequence[VariantLocation]) -> list[list[int]]:
    """Runs of neighbouring locations: at most ``GAP`` syllables apart, without a shad between them nor
    in the base witness, each of at most ``MAX_CHANGE`` syllables (punctuation, spaces and head marks that
    witnesses add do not count)."""

    def small(location: VariantLocation) -> bool:
        return not _STOP.search(texts[0], *location.base_span) and all(
            len(_tokens(text, *span)) <= MAX_CHANGE for text, span in zip(texts, location.spans)
        )

    def close(previous: VariantLocation, location: VariantLocation) -> bool:
        return not any(
            _STOP.search(text, end, start) or len(_tokens(text, end, start)) > GAP
            for text, (_, end), (start, _) in zip(texts, previous.spans, location.spans)
        )

    runs: list[list[int]] = []
    for i, location in enumerate(locations):
        if not small(location):
            continue
        if runs and runs[-1][-1] == i - 1 and close(locations[i - 1], location):
            runs[-1].append(i)
        else:
            runs.append([i])
    return runs


def _window(text: str, w: int, locations: Sequence[VariantLocation], run: list[int]) -> list[_Token]:
    """Witness ``w``'s syllables over a run of locations, with up to ``AROUND`` on each side: within the
    text every witness shares (up to the neighbouring locations) and not across a shad."""
    first, last = run[0], run[-1]
    start, end = locations[first].spans[w][0], locations[last].spans[w][1]
    low = locations[first - 1].spans[w][1] if first else 0
    high = locations[last + 1].spans[w][0] if last + 1 < len(locations) else len(text)
    low = max((m.end() for m in _STOP.finditer(text, low, start)), default=low)
    high = next((m.start() for m in _STOP.finditer(text, end, high)), high)
    return _tokens(text, low, start)[-AROUND:] + _tokens(text, start, end) + _tokens(text, end, high)[:AROUND]
