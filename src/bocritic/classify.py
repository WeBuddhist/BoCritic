"""Classifier: how a reading differs from the base witness's reading.

Carried over from pydurma-ui's classifier (``pydurma_ui/collation/classify.py``, core-13, MIT) in its
layers:

- surface: characters are set aside layer by layer, cumulatively (Unicode and graphical variants,
  whitespace, punctuation, tsheg, the mark ༵), and the first layer after which the readings are
  equal is the class;
- length: a reading over ``MAX_LETTER_COMPARISON`` characters (a missing or added passage) is an
  insertion, a deletion or divergent, without letter-by-letter analysis;
- compound: one reading writes out a compound of the other (``compounds.py``);
- letter: the syllables are aligned and each change is classified (abbreviations, Sanskrit
  stacking, look-alike letters, homophones, verb forms, case markers, structural, residual).
  A change can get several classes; a reading's classes are those of all its changes.

Which letters look alike and which contractions are used depend on the witnesses' scripts
(``data/confusions.tsv``). BoCritic has no abbreviation or compound list of its own (ADR 0002): the
caller can give its own (``WordLists``), and ``classification.py`` adds what BoOrtho has.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from typing import Any

from .compounds import is_whole_compound
from .particles import PA_BA_PARTICLES, PARTICLE_GROUP, attached_stems, fits, is_particle, particle_stems
from .segments import HEAD_MARK_RE, PUNCTUATION_RE, TSHEG_RE
from .taxonomy import ranked
from .tibetan import is_valid_syllable
from .unicode import graphical
from .verbs import same_verb, transitivity_pair
from .word_lists import NO_LISTS, WordLists
from .words import quietly

# Longer readings (in characters) are not compared letter by letter: the time it takes is quadratic.
MAX_LETTER_COMPARISON = 5000

# The scripts a witness can be in: which letters look alike differs between them.
SCRIPTS = ("uchen", "ume")
DEFAULT_SCRIPT = "uchen"

_DATA = Path(__file__).parent / "data"


@dataclass(frozen=True)
class Difference:
    """How a reading differs from the base witness's reading.

    ``classes`` are its difference classes, least substantive first (``()`` if it is the same).
    ``forms`` says which of the two forms the reading has, for the classes that oppose two:
    ``abbreviation`` (``expanded`` or ``contracted``) and ``stacking`` (``stacked`` or ``split``);
    a class is left out when the reading has both. ``validity_mismatch`` flags a syllable that is valid
    Tibetan, or a particle that agrees with the syllable before it, in one of the two readings only.
    """

    classes: tuple[str, ...] = ()
    forms: tuple[tuple[str, str], ...] = ()
    validity_mismatch: bool = False


def classify(
    base: str, other: str, scripts: Iterable[str] = (DEFAULT_SCRIPT,), lists: WordLists = NO_LISTS
) -> Difference:
    """How ``other`` differs from ``base``. ``scripts`` are those of the witnesses that have either: a
    misreading in any of them counts."""
    if base == other:
        return Difference()
    surface = _surface(base, other)
    if surface is not None:
        return Difference((surface,))
    if max(len(base), len(other)) > MAX_LETTER_COMPARISON:
        if not other.strip():
            return Difference(("deletion",))
        return Difference(("insertion" if not base.strip() else "divergent",))
    if is_whole_compound(_syllables(base), _syllables(other), lists):
        return Difference(("compound",))
    found = _letter(base, other, _Settings(tuple(sorted(set(scripts))), lists))
    forms = tuple((c, next(iter(f))) for c, f in sorted(found.forms.items()) if len(f) == 1)
    return Difference(ranked(found.tags), forms, found.mismatch)


# --- surface layer ---------------------------------------------------------------

_WHITESPACE_RE = re.compile(r"\s+")
_MARK_RE = re.compile(r"[༵༷]")

_SURFACE_LAYERS: list[tuple[str, Callable[[str], str]]] = [
    ("graphical_unicode", graphical),
    ("whitespace_linebreak", lambda s: _WHITESPACE_RE.sub("", s)),
    ("punctuation", lambda s: PUNCTUATION_RE.sub("", s)),
    ("tsheg_merge_split", lambda s: TSHEG_RE.sub("", s)),
    ("mark_0f35", lambda s: _MARK_RE.sub("", s)),
]


def _surface(a: str, b: str) -> str | None:
    for key, strip in _SURFACE_LAYERS:
        before = a, b
        a, b = strip(a), strip(b)
        if a == b:
            if key == "punctuation" and HEAD_MARK_RE.findall(before[0]) != HEAD_MARK_RE.findall(before[1]):
                return "yig_mgo"
            return key
    return None


# --- letter layer ------------------------------------------------------------------

_SYLLABLE_SPLIT = re.compile(r"[\s་༌࿒༁-༊།-༔༶༸༺-༽࿐-࿔]+")
ABBREVIATION_MARK = "༴"  # bsdus rtags (U+0F34), kept as a syllable of its own
_NON_TIBETAN = re.compile(r"[^ༀ-࿿\s​-‍]")
_DIGITS = re.compile(r"[༠-༳]")

_TOP_VOWELS = set("ིེོྀ")
_PREFIXES = "གདབམའ"


@lru_cache(maxsize=65536)
def _split(s: str) -> tuple[str, ...]:
    s = _MARK_RE.sub("", graphical(s)).replace(ABBREVIATION_MARK, f" {ABBREVIATION_MARK} ")
    return tuple(x for x in _SYLLABLE_SPLIT.split(s) if x)


def _syllables(s: str) -> list[str]:
    """The syllables of a reading, without tsheg or punctuation; ༴ is a syllable of its own."""
    return list(_split(s))


def _abbreviates(a: list[str], b: list[str]) -> bool:
    """Whether ``a`` and ``b`` are the same once each ༴ stands for any run of the other side's
    syllables (several runs; a ༴ on both sides matches)."""

    seen, todo = set(), [(0, 0)]
    while todo:
        i, j = todo.pop()
        if (i, j) in seen:
            continue
        seen.add((i, j))
        if i == len(a) or j == len(b):
            if all(s == ABBREVIATION_MARK for s in a[i:] + b[j:]):
                return True
        elif ABBREVIATION_MARK in (a[i], b[j]):
            todo += [(i + 1, j), (i, j + 1)]
        elif a[i] == b[j]:
            todo.append((i + 1, j + 1))
    return False


def _unstack(s: str) -> str:
    """Letters only, subjoined letters written as base letters (ྟ -> ཏ)."""
    return "".join(chr(ord(c) - 0x50) if "ྐ" <= c <= "ྼ" else c for c in s)


def is_stacking(a: list[str], b: list[str]) -> bool:
    """Same letters, stacked in one syllable on one side and split (or unstacked) on the other,
    where a stacked syllable is not valid Tibetan (Sanskrit; a subjoined ྶ suffix is an abbreviation)."""
    ja, jb = "".join(a), "".join(b)
    if not a or not b or _unstack(ja) != _unstack(jb) or ja.replace("ྶ", "ས") == jb.replace("ྶ", "ས"):
        return False
    return not all(is_native(s) for s in a + b)


_LONG_VOWEL = re.compile("ཱ")
# a syllable starting with a vowel sign or a subjoined letter
_STRAY = re.compile("(?:^|[\\s་-༔])[ཱ-྇ྍ-ྼ]")


def _vowel_length(a: list[str], b: list[str]) -> bool:
    """Sanskrit with a long vowel (ཱ) written short on one side: ཤཱནྟིར / ཤནྟིར."""
    ja, jb = "".join(a), "".join(b)
    return ja != jb and _LONG_VOWEL.sub("", ja) == _LONG_VOWEL.sub("", jb) and not all(is_native(s) for s in a + b)


def _stacked_form(a: list[str], b: list[str]) -> str:
    """Whether ``b`` is the ``stacked`` or the ``split`` form of the same letters as ``a``."""
    if len(a) != len(b):
        return "stacked" if len(b) < len(a) else "split"
    subjoined = [sum("ྐ" <= c <= "ྼ" for c in "".join(side)) for side in (a, b)]
    return "stacked" if subjoined[1] > subjoined[0] else "split"


def is_native(s: str) -> bool:
    """Valid Tibetan, also once an attached particle is removed (པདྨར is valid, པདྨ is not)."""
    stems = attached_stems(s)
    return is_valid_syllable(s) and (not stems or any(is_valid_syllable(x) for x in stems))


# --- abbreviations (bsdus yig) ---

_ABBREVIATION_MARKS = re.compile("[༴༹ཾཌཊྶ]")
_JUNCTION = re.compile(r"([ཀ-ཬ])\1([ཱ-྄])")  # a letter doubled across a syllable boundary


def _collapse_junction(s: str) -> str:
    """ལུགསསུ -> ལུགསུ: the doubled letter of two merged syllables written once."""
    previous = None
    while previous != s:
        previous, s = s, _JUNCTION.sub(r"\1\2", s)
    return s


def _abbreviation(a: list[str], b: list[str], how: _Settings) -> bool:
    """Whether one side is a scribal abbreviation of the other: a pair the caller lists, two syllables
    merged into one that is not valid Tibetan (ལུགས་སུ / ལུགསུ, འཚལ་ལོ / འཚལོ), ྶ for a final ས, or a
    script's contractions (Ume ཾ for མ)."""
    ja, jb = "".join(a), "".join(b)
    if not ja or not jb or ja == jb:
        return False
    if how.lists.abbreviates(ja, jb):
        return True
    shorter, longer = sorted((a, b), key=len)
    if (
        len(shorter) < len(longer)
        and _collapse_junction(ja) == _collapse_junction(jb)
        and not all(is_native(s) for s in shorter)
    ):
        return True
    if ja.replace("ྶ", "ས") == jb.replace("ྶ", "ས"):
        return True
    return len(a) == len(b) and all(x == y or _substitutes(x, y, "contraction", how.scripts) for x, y in zip(a, b))


def _abbreviation_form(a: list[str], b: list[str]) -> str:
    """Whether ``b`` is the ``expanded`` or the ``contracted`` form of ``a``: more syllables, fewer
    abbreviation marks, more letters."""

    def size(syllables: list[str]) -> tuple[int, int, int]:
        text = "".join(syllables)
        return sum(s != ABBREVIATION_MARK for s in syllables), -len(_ABBREVIATION_MARKS.findall(text)), len(text)

    return "expanded" if size(b) > size(a) else "contracted"


@lru_cache(maxsize=1)
def _script_pairs() -> dict[tuple[str, str], frozenset[frozenset[str]]]:
    """(kind, script) -> the pairs of strings read or written for one another, from data/confusions.tsv."""
    pairs: dict[tuple[str, str], set[frozenset[str]]] = {}
    for line in (_DATA / "confusions.tsv").read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or not line.strip():
            continue
        kind, a, b, scripts, *_ = line.split("\t")
        for script in scripts.split(","):
            pairs.setdefault((kind, script), set()).add(frozenset((a, b)))
    return {key: frozenset(found) for key, found in pairs.items()}


def confusions(kind: str, scripts: Iterable[str]) -> frozenset[frozenset[str]]:
    """The pairs of ``kind`` (``lookalike`` or ``contraction``) in any of ``scripts``."""
    return frozenset().union(*(_script_pairs().get((kind, script), frozenset()) for script in scripts))


@lru_cache(maxsize=65536)
def _substitutes(x: str, y: str, kind: str, scripts: tuple[str, ...]) -> bool:
    """Whether ``y`` is ``x`` with some of its letters as others of ``kind`` (``lookalike`` or
    ``contraction``) in one of ``scripts``; look-alikes also cover a missing or extra top vowel."""
    pairs = confusions(kind, scripts)
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
        a, b = x[i1:i2], y[j1:j2]
        if tag == "equal" or frozenset((a, b)) in pairs:
            continue
        if tag == "replace" and len(a) == len(b):
            if not all(frozenset((ca, cb)) in pairs for ca, cb in zip(a, b)):
                return False
        elif kind != "lookalike" or tag == "replace" or not set(a + b) <= _TOP_VOWELS:
            return False
    return True


def _prefixed(x: str, y: str) -> bool:
    """Whether one syllable is the other with a prefix letter (བྱེར / དབྱེར)."""
    short, long = sorted((x, y), key=len)
    return len(long) == len(short) + 1 and long[0] in _PREFIXES and long[1:] == short and is_valid_syllable(long)


# --- homophones ---


@lru_cache(maxsize=2)
def _phonetics(schema: str) -> Any:
    import bophono

    return bophono.UnicodeToApi(schema=schema)


@lru_cache(maxsize=131072)
def _sound(s: str, schema: str) -> str:
    try:
        with quietly():  # bophono prints the syllables it cannot read
            return str(_phonetics(schema).get_api(s)).replace(" ", "")
    except Exception:  # bophono can fail on non-standard syllables
        return ""


def _homophones(x: str, y: str, *, strict: bool = False) -> bool:
    """Same Standard Tibetan pronunciation (``strict``: tone and aspiration included), or same
    pronunciation once tone, aspiration, nasalization and vowel length are ignored."""
    schema = "MST" if strict else "BDRC_lenient"
    sx = _sound(x, schema)
    return bool(sx) and sx == _sound(y, schema)


# --- one change ---


def _classify_pair(x: str, y: str, scripts: tuple[str, ...]) -> list[str]:
    """The classes of one aligned syllable pair that differs."""
    lookalike = _substitutes(x, y, "lookalike", scripts)
    gx, gy = PARTICLE_GROUP.get(x), PARTICLE_GROUP.get(y)
    if gx and gy:  # a misreading can also turn a particle into another (Ume སོ / པོ)
        return ["visual_ocr_confusion"] * lookalike + ["case_marker/allomorph" if gx == gy else "case_marker/change"]
    if x.replace("པ", "བ") == y.replace("པ", "བ"):
        return ["case_marker/allomorph" if x in PA_BA_PARTICLES or y in PA_BA_PARTICLES else "pa_ba"]
    tags = ["verb_transitivity"] if transitivity_pair(x, y) else ["verb_form"] if same_verb(x, y) else []
    sx, sy = particle_stems(x), particle_stems(y)
    # a marker added, removed or changed (བོ / བོས / བོར); not the ས of a verb's past (གཡོ / གཡོས)
    if not tags and (y in sx or x in sy or sx & sy):
        return ["case_marker/change"]
    if lookalike:
        tags.append("visual_ocr_confusion")
    if _homophones(x, y, strict=True):
        tags.append("homophone_strict")
    elif _homophones(x, y):
        tags.append("homophone")
    elif not tags and _prefixed(x, y):
        tags.append("prefix")
    return tags or ["unfolded_1to1"]


def _classify_indel(syls: list[str], inserted: bool) -> str:
    if all(is_particle(s) for s in syls):
        return "case_marker/change"
    return "insertion" if inserted else "deletion"


@dataclass(frozen=True)
class _Settings:
    """What the comparison goes by: the witnesses' scripts and the caller's lists."""

    scripts: tuple[str, ...]
    lists: WordLists


@dataclass
class _Found:
    tags: set[str] = field(default_factory=set)
    forms: dict[str, set[str]] = field(default_factory=dict)
    mismatch: bool = False

    def add(self, tag: str, form: str | None = None) -> None:
        self.tags.add(tag)
        if form is not None:
            self.forms.setdefault(tag, set()).add(form)

    def convention(self, a: list[str], b: list[str], how: _Settings) -> bool:
        """Record an abbreviation or a Sanskrit stacking between ``a`` and ``b``, if there is one."""
        if is_stacking(a, b):  # before abbreviations: a caller's list can have Sanskrit stackings
            self.add("stacking", _stacked_form(a, b))
        elif _vowel_length(a, b):
            self.add("stacking")
        elif _abbreviation(a, b, how):
            self.add("abbreviation", _abbreviation_form(a, b))
        else:
            return False
        return True


def _letter(a: str, b: str, how: _Settings) -> _Found:
    found = _Found()
    if bool(_NON_TIBETAN.search(a)) != bool(_NON_TIBETAN.search(b)):
        # stray characters (a page header's number) do not hide what else differs
        found.add("garbage_nontibetan")
        a, b = _NON_TIBETAN.sub("", a), _NON_TIBETAN.sub("", b)
        a, b = _DIGITS.sub("", a), _DIGITS.sub("", b)  # a page number
        if not _syllables(a) or not _syllables(b):
            return found
    if bool(_STRAY.search(a)) != bool(_STRAY.search(b)):  # a fragment (``_syllables`` leaves it out)
        found.add("garbage_nontibetan")
    sa, sb = _syllables(a), _syllables(b)
    if sa == sb:
        return found if found.tags else _Found({"unfolded_1to1"})
    if Counter(sa) == Counter(sb):
        found.add("reordering")
        return found
    for op, i1, i2, j1, j2 in SequenceMatcher(None, sa, sb, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        # a ༴ shared by both sides just before or after the change can stand for it
        before = int(i1 > 0 and sa[i1 - 1] == ABBREVIATION_MARK)
        after = int(i2 < len(sa) and sa[i2] == ABBREVIATION_MARK)
        ea, eb = sa[i1 - before : i2 + after], sb[j1 - before : j2 + after]
        if (before or after or ABBREVIATION_MARK in ea + eb) and _abbreviates(ea, eb):
            found.add("abbreviation", _abbreviation_form(ea, eb))
            continue
        _block(
            [x for x in sa[i1:i2] if x != ABBREVIATION_MARK],
            [y for y in sb[j1:j2] if y != ABBREVIATION_MARK],
            how,
            found,
            (sa[i1 - 1] if i1 else "", sb[j1 - 1] if j1 else ""),
        )
    if not found.tags:  # same syllables, differences the surface layer does not cover
        found.add("unfolded_1to1")
    return found


def _with_particles(
    a: list[str], b: list[str], scripts: tuple[str, ...]
) -> tuple[tuple[list[str], list[str]], tuple[list[str], list[str]]] | None:
    """When the longer of ``a`` and ``b`` is the other, syllable for syllable the same word (verb forms,
    homophones, look-alikes...), plus particles at its start or end (འདེབས / དེབས་སོ): the syllables to
    compare one to one, and the particles added (as ``(a, b)`` pairs, one side empty)."""
    n = abs(len(a) - len(b))
    if not n or not a or not b:
        return None
    longer = a if len(a) > len(b) else b
    for extra, rest in ((longer[-n:], longer[:-n]), (longer[:n], longer[n:])):
        if not all(is_particle(s) for s in extra):
            continue
        pair = (rest, b) if longer is a else (a, rest)
        if all(x == y or _classify_pair(x, y, scripts) != ["unfolded_1to1"] for x, y in zip(*pair)):
            return pair, ((extra, []) if longer is a else ([], extra))
    return None


def _block(a: list[str], b: list[str], how: _Settings, found: _Found, before: tuple[str, str] = ("", "")) -> None:
    """Record the classes of one changed run of syllables (``a`` in the base, ``b`` in the other
    reading, after the syllables ``before``)."""
    if not a and not b:
        return
    if not a:
        found.add(_classify_indel(b, inserted=True))
    elif not b:
        found.add(_classify_indel(a, inserted=False))
    elif found.convention(a, b, how):
        return
    elif len(a) == len(b):
        for k, (x, y) in enumerate(zip(a, b)):
            px, py = (a[k - 1], b[k - 1]) if k else before
            if x == y or found.convention([x], [y], how):
                continue
            if {x, y} == {"གྱིས", "གྱི"} and px == py and px in ("པར", "བར"):
                found.add("homophone")  # V-པར་གྱིས: the imperative of བྱེད, its ས dropped
                continue
            for tag in _classify_pair(x, y, how.scripts):
                found.add(tag)
            fx, fy = fits(px, x), fits(py, y)
            found.mismatch |= is_valid_syllable(x) != is_valid_syllable(y)
            found.mismatch |= fx is not None and fy is not None and fx != fy
    elif (split := _with_particles(a, b, how.scripts)) is not None:
        (pa, pb), (xa, xb) = split
        _block(pa, pb, how, found, before)
        _block(xa, xb, how, found)
    elif _homophones("་".join(a), "་".join(b)):
        found.add("homophone")
    else:
        found.add("divergent")
