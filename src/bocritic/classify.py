"""Classifier: the difference classes of a reading against the base witness's reading.

Carried over from pydurma-ui's classifier (``pydurma_ui/collation/classify.py`` and
``compounds.py``, core-13, MIT) in its layers:

- surface: characters are set aside layer by layer, cumulatively (Unicode and graphical variants,
  whitespace, punctuation, tsheg, the mark ༵), and the first layer after which the readings are
  equal is the class;
- length: a reading over ``MAX_SYLLABLES`` syllables (a missing or added passage) is an
  insertion, a deletion or divergent, without letter-by-letter analysis;
- compound: one reading writes out a compound of the other (རྣམ་ཐར / རྣམ་པར་ཐར་པ);
- letter: the syllables are aligned and each change is classified (abbreviations, Sanskrit
  stacking, look-alike letters, homophones, verb forms, case markers, structural, residual).
  A change can get several classes; a reading's classes are those of all its changes.

What BoCritic does not carry over (ADR 0002): pydurma-ui's abbreviation, particle-word and compound
lists (a word is what botok's dictionary has), its scripts (every witness is read as Uchen), and
its allomorph check (particle rules come from BoOrtho). Its heuristics and their data
(``data/confusions.tsv``, ``data/verb_forms.txt``, ``data/verb_pairs.txt``) are copied unchanged.
"""

from __future__ import annotations

import contextlib
import io
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from functools import cache, lru_cache
from pathlib import Path
from typing import Any

from .segments import HEAD_MARK_RE, PUNCTUATION_RE, TSHEG_RE
from .taxonomy import ranked
from .tibetan import is_valid_syllable
from .unicode import graphical
from .words import MAX_WORD, is_word

# Readings longer than this (in syllables) are not compared letter by letter.
MAX_SYLLABLES = 8

_DATA = Path(__file__).parent / "data"


def classify(base: str, other: str) -> tuple[str, ...]:
    """The classes of ``other`` against ``base``, least to most substantive; ``()`` if they are the same."""
    if base == other:
        return ()
    surface = _surface(base, other)
    if surface is not None:
        return (surface,)
    if max(len(_syllables(base)), len(_syllables(other))) > MAX_SYLLABLES:
        if not other.strip():
            return ("deletion",)
        return ("insertion",) if not base.strip() else ("divergent",)
    if _whole_compound(_syllables(base), _syllables(other)):
        return ("compound",)
    return ranked(_letter(base, other).tags)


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

_CASE_GROUPS = {
    "genitive": ["གི", "ཀྱི", "གྱི", "འི", "ཡི"],
    "agentive": ["གིས", "ཀྱིས", "གྱིས", "ཡིས"],
    "la_don": ["སུ", "ར", "རུ", "དུ", "ཏུ"],
    "la": ["ལ"],
    "na": ["ན"],
    "nas": ["ནས"],
    "las": ["ལས"],
    "topic": ["ནི"],
    "concessive": ["ཀྱང", "ཡང", "འང"],
    "continuative": ["སྟེ", "ཏེ", "དེ"],
    "conjunctive": ["ཅིང", "ཞིང", "ཤིང"],
    "quotative": ["ཅེས", "ཞེས", "ཤེས"],
    "indefinite": ["ཅིག", "ཞིག", "ཤིག"],
    "disjunctive": ["གམ", "ངམ", "དམ", "ནམ", "བམ", "མམ", "འམ", "རམ", "ལམ", "སམ", "ཏམ"],
    "final": ["གོ", "ངོ", "དོ", "ནོ", "བོ", "མོ", "འོ", "རོ", "ལོ", "སོ", "ཏོ"],
    "comitative": ["དང"],
}
_PARTICLE_GROUP = {p: group for group, forms in _CASE_GROUPS.items() for p in forms}
# Nominalizer པ/བ (and its case-marked forms): the choice depends on the preceding syllable.
_PA_BA_PARTICLES = {f"{c}{s}" for c in "པབ" for s in ("", "ར", "ས", "འི", "འོ", "འམ", "འང", "ོ", "ོར", "ོས", "ོའི")}
_ATTACHED = ("འིའོ", "འིའམ", "འིའང", "འོའམ", "འོའང", "འི", "འོ", "འམ", "འང", "ས", "ར")
_TOP_VOWELS = set("ིེོྀ")
_PREFIXES = "གདབམའ"


@lru_cache(maxsize=65536)
def _split(s: str) -> tuple[str, ...]:
    s = _MARK_RE.sub("", graphical(s)).replace(ABBREVIATION_MARK, f" {ABBREVIATION_MARK} ")
    return tuple(x for x in _SYLLABLE_SPLIT.split(s) if x)


def _syllables(s: str) -> list[str]:
    """The syllables of a reading, without tsheg or punctuation; ༴ is a syllable of its own."""
    return list(_split(s))


def _is_particle(s: str) -> bool:
    return s in _PARTICLE_GROUP or s in _PA_BA_PARTICLES


def _abbreviates(a: list[str], b: list[str]) -> bool:
    """Whether ``a`` and ``b`` are the same once each ༴ stands for any run of the other side's
    syllables (several runs; a ༴ on both sides matches)."""

    @cache
    def match(i: int, j: int) -> bool:
        if i == len(a) or j == len(b):
            return all(x == ABBREVIATION_MARK for x in a[i:]) and all(y == ABBREVIATION_MARK for y in b[j:])
        if a[i] == ABBREVIATION_MARK:
            return match(i + 1, j) or match(i, j + 1)
        if b[j] == ABBREVIATION_MARK:
            return match(i, j + 1) or match(i + 1, j)
        return a[i] == b[j] and match(i + 1, j + 1)

    return match(0, 0)


def _unstack(s: str) -> str:
    """Letters only, subjoined letters written as base letters (ྟ -> ཏ)."""
    return "".join(chr(ord(c) - 0x50) if "ྐ" <= c <= "ྼ" else c for c in s)


def _stacking(a: list[str], b: list[str]) -> bool:
    """Same letters, stacked in one syllable on one side and split (or unstacked) on the other,
    where a stacked syllable is not valid Tibetan (Sanskrit; a subjoined ྶ suffix is an abbreviation)."""
    ja, jb = "".join(a), "".join(b)
    if not a or not b or _unstack(ja) != _unstack(jb) or ja.replace("ྶ", "ས") == jb.replace("ྶ", "ས"):
        return False
    return not all(_native(s) for s in a + b)


_LONG_VOWEL = re.compile("ཱ")
# a syllable starting with a vowel sign or a subjoined letter
_STRAY = re.compile("(?:^|[\\s་-༔])[ཱ-྇ྍ-ྼ]")


def _vowel_length(a: list[str], b: list[str]) -> bool:
    """Sanskrit with a long vowel (ཱ) written short on one side: ཤཱནྟིར / ཤནྟིར."""
    ja, jb = "".join(a), "".join(b)
    return ja != jb and _LONG_VOWEL.sub("", ja) == _LONG_VOWEL.sub("", jb) and not all(_native(s) for s in a + b)


def _native(s: str) -> bool:
    """Valid Tibetan, also once an attached particle is removed (པདྨར is valid, པདྨ is not)."""
    stems = _attached_stems(s)
    return is_valid_syllable(s) and (not stems or any(is_valid_syllable(x) for x in stems))


# --- abbreviations (bsdus yig) ---

_JUNCTION = re.compile(r"([ཀ-ཬ])\1([ཱ-྄])")  # a letter doubled across a syllable boundary


def _collapse_junction(s: str) -> str:
    """ལུགསསུ -> ལུགསུ: the doubled letter of two merged syllables written once."""
    previous = None
    while previous != s:
        previous, s = s, _JUNCTION.sub(r"\1\2", s)
    return s


def _merged_abbreviation(a: list[str], b: list[str]) -> bool:
    """Whether one side is a scribal abbreviation of the other: two syllables merged into one that is
    not valid Tibetan (ལུགས་སུ / ལུགསུ, འཚལ་ལོ / འཚལོ), or ྶ for a final ས. (pydurma-ui also looks
    the pair up in its abbreviation list; BoCritic leaves that to BoOrtho's lexicon.)"""
    ja, jb = "".join(a), "".join(b)
    if not ja or not jb or ja == jb:
        return False
    shorter, longer = sorted((a, b), key=len)
    if (
        len(shorter) < len(longer)
        and _collapse_junction(ja) == _collapse_junction(jb)
        and not all(_native(s) for s in shorter)
    ):
        return True
    return ja.replace("ྶ", "ས") == jb.replace("ྶ", "ས")


def _attached_stems(s: str) -> set[str]:
    stems: set[str] = set()
    for suffix in _ATTACHED:
        if s.endswith(suffix) and len(s) > len(suffix):
            stem = s[: -len(suffix)]
            stems.update((stem, stem + "འ"))
    return stems


def _particle_stems(s: str) -> set[str]:
    """The stems ``s`` can be with an attached case marker (བོས, བོར -> བོ). The markers only attach
    to a syllable without a suffix: in བཞགས or བབས the ས is a second suffix."""
    stems = set()
    for suffix in _ATTACHED:
        if s.endswith(suffix) and len(s) > len(suffix):
            stem = s[: -len(suffix)]
            if is_valid_syllable(stem + "འ"):  # དགའ + ར is written དགར
                stems.add(stem + "འ")
            if _open(stem):
                stems.add(stem)
    return stems


def _open(stem: str) -> bool:
    """Whether a syllable has no suffix: it ends with a vowel sign or a subjoined letter, or it is
    a single letter."""
    last = stem[-1]
    return "ཱ" <= last <= "྄" or "ྐ" <= last <= "ྼ" or len(stem) == 1


@lru_cache(maxsize=1)
def _lookalike_pairs() -> frozenset[frozenset[str]]:
    """Pairs of letters read for one another in Uchen, from data/confusions.tsv."""
    pairs = set()
    for line in (_DATA / "confusions.tsv").read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or not line.strip():
            continue
        kind, a, b, scripts, *_ = line.split("\t")
        if kind == "lookalike" and "uchen" in scripts.split(","):
            pairs.add(frozenset((a, b)))
    return frozenset(pairs)


@lru_cache(maxsize=65536)
def _lookalike(x: str, y: str) -> bool:
    """Whether ``y`` is ``x`` with some of its letters read as others that look alike, or with a
    missing or extra top vowel."""
    pairs = _lookalike_pairs()
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
        a, b = x[i1:i2], y[j1:j2]
        if tag == "equal" or frozenset((a, b)) in pairs:
            continue
        if tag == "replace" and len(a) == len(b):
            if not all(frozenset((ca, cb)) in pairs for ca, cb in zip(a, b)):
                return False
        elif tag == "replace" or not set(a + b) <= _TOP_VOWELS:
            return False
    return True


def _prefixed(x: str, y: str) -> bool:
    """Whether one syllable is the other with a prefix letter (བྱེར / དབྱེར)."""
    short, long = sorted((x, y), key=len)
    return len(long) == len(short) + 1 and long[0] in _PREFIXES and long[1:] == short and is_valid_syllable(long)


# --- verbs ---


def _verb_lines(name: str) -> list[tuple[int, str]]:
    text = (_DATA / name).read_text(encoding="utf-8")
    return [(n, line) for n, line in enumerate(text.splitlines()) if not line.startswith("#")]


@lru_cache(maxsize=1)
def _verb_forms() -> dict[str, int]:
    """Syllable -> verb id, from one paradigm per line (forms separated by "," or "=>")."""
    forms: dict[str, int] = {}
    for n, line in _verb_lines("verb_forms.txt"):
        for form in re.split(r",|=>", line):
            form = TSHEG_RE.sub("", form.strip())
            if form:
                forms.setdefault(form, n)
    return forms


@lru_cache(maxsize=1)
def _verb_pairs() -> dict[str, frozenset[tuple[int, bool | None]]]:
    """Form -> the pairs of intransitive and transitive verbs it is a form of (line in data/verb_pairs.txt,
    whether of the transitive one, None for a form of both), with the forms of verb_forms.txt."""
    paradigms: dict[int, set[str]] = {}
    for form, verb in _verb_forms().items():
        paradigms.setdefault(verb, set()).add(form)
    out: dict[str, set[tuple[int, bool | None]]] = {}
    for n, line in _verb_lines("verb_pairs.txt"):
        if not line.strip():
            continue
        sides = []
        for side in line.split("\t"):
            forms = {TSHEG_RE.sub("", f.strip()) for f in side.split(",")} - {""}
            verb = _verb_forms().get(TSHEG_RE.sub("", side.split(",")[0].strip()), -1)
            sides.append(forms | paradigms.get(verb, set()))
        both = sides[0] & sides[1]
        for transitive, forms in enumerate(sides):
            for form in forms:
                out.setdefault(form, set()).add((n, None if form in both else bool(transitive)))
    return {form: frozenset(pairs) for form, pairs in out.items()}


def _same_verb(x: str, y: str) -> bool:
    """Forms of one verb, or of a pair where one is a form of both verbs (སྟིམ's imperative ཐིམ)."""
    forms, pairs = _verb_forms(), _verb_pairs()
    if x in forms and forms.get(x) == forms.get(y):
        return True
    lines = {n for n, _ in pairs.get(y, ())}
    return any(n in lines and (t is None or (n, None) in pairs[y]) for n, t in pairs.get(x, ()))


def _transitivity_pair(x: str, y: str) -> bool:
    """Whether ``x`` and ``y`` are forms of the intransitive and transitive verbs of a pair (གྱུར / བསྒྱུར)."""
    pairs = _verb_pairs()
    return any(t is not None and (n, not t) in pairs.get(y, ()) for n, t in pairs.get(x, ()))


# --- homophones ---


@lru_cache(maxsize=2)
def _phonetics(schema: str) -> Any:
    import bophono

    return bophono.UnicodeToApi(schema=schema)


@lru_cache(maxsize=131072)
def _sound(s: str, schema: str) -> str:
    try:
        with contextlib.redirect_stdout(io.StringIO()):  # bophono prints the syllables it cannot read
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


def _classify_pair(x: str, y: str) -> list[str]:
    """The classes of one aligned syllable pair that differs."""
    lookalike = _lookalike(x, y)
    gx, gy = _PARTICLE_GROUP.get(x), _PARTICLE_GROUP.get(y)
    if gx and gy:  # a misreading can also turn a particle into another
        return ["visual_ocr_confusion"] * lookalike + ["case_marker/allomorph" if gx == gy else "case_marker/change"]
    if x.replace("པ", "བ") == y.replace("པ", "བ"):
        return ["case_marker/allomorph" if x in _PA_BA_PARTICLES or y in _PA_BA_PARTICLES else "pa_ba"]
    tags = ["verb_transitivity"] if _transitivity_pair(x, y) else ["verb_form"] if _same_verb(x, y) else []
    sx, sy = _particle_stems(x), _particle_stems(y)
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
    if all(_is_particle(s) for s in syls):
        return "case_marker/change"
    return "insertion" if inserted else "deletion"


@dataclass
class _Found:
    tags: set[str] = field(default_factory=set)

    def add(self, tag: str) -> None:
        self.tags.add(tag)

    def convention(self, a: list[str], b: list[str]) -> bool:
        """Record an abbreviation or a Sanskrit stacking between ``a`` and ``b``, if there is one."""
        if _stacking(a, b) or _vowel_length(a, b):
            self.add("stacking")
        elif _merged_abbreviation(a, b):
            self.add("abbreviation")
        else:
            return False
        return True


def _letter(a: str, b: str) -> _Found:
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
            found.add("abbreviation")
            continue
        _block(
            [x for x in sa[i1:i2] if x != ABBREVIATION_MARK],
            [y for y in sb[j1:j2] if y != ABBREVIATION_MARK],
            found,
            (sa[i1 - 1] if i1 else "", sb[j1 - 1] if j1 else ""),
        )
    if not found.tags:  # same syllables, differences the surface layer does not cover
        found.add("unfolded_1to1")
    return found


def _with_particles(
    a: list[str], b: list[str]
) -> tuple[tuple[list[str], list[str]], tuple[list[str], list[str]]] | None:
    """When the longer of ``a`` and ``b`` is the other, syllable for syllable the same word (verb forms,
    homophones, look-alikes...), plus particles at its start or end (འདེབས / དེབས་སོ): the syllables to
    compare one to one, and the particles added (as ``(a, b)`` pairs, one side empty)."""
    n = abs(len(a) - len(b))
    if not n or not a or not b:
        return None
    longer = a if len(a) > len(b) else b
    for extra, rest in ((longer[-n:], longer[:-n]), (longer[:n], longer[n:])):
        if not all(_is_particle(s) for s in extra):
            continue
        pair = (rest, b) if longer is a else (a, rest)
        if all(x == y or _classify_pair(x, y) != ["unfolded_1to1"] for x, y in zip(*pair)):
            return pair, ((extra, []) if longer is a else ([], extra))
    return None


def _block(a: list[str], b: list[str], found: _Found, before: tuple[str, str] = ("", "")) -> None:
    """Record the classes of one changed run of syllables (``a`` in the base, ``b`` in the other
    reading, after the syllables ``before``)."""
    if not a and not b:
        return
    if not a:
        found.add(_classify_indel(b, inserted=True))
    elif not b:
        found.add(_classify_indel(a, inserted=False))
    elif found.convention(a, b):
        return
    elif len(a) == len(b):
        for k, (x, y) in enumerate(zip(a, b)):
            px, py = (a[k - 1], b[k - 1]) if k else before
            if x == y or found.convention([x], [y]):
                continue
            if {x, y} == {"གྱིས", "གྱི"} and px == py and px in ("པར", "བར"):
                found.add("homophone")  # V-པར་གྱིས: the imperative of བྱེད, its ས dropped
                continue
            for tag in _classify_pair(x, y):
                found.add(tag)
    elif (split := _with_particles(a, b)) is not None:
        (pa, pb), (xa, xb) = split
        _block(pa, pb, found, before)
        _block(xa, xb, found)
    elif _homophones("་".join(a), "་".join(b)):
        found.add("homophone")
    else:
        found.add("divergent")


# --- compounds written out / contracted (bsdus tshig) ---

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
    verbs = _verb_forms()
    return x.removeprefix("འ") == y.removeprefix("འ") or (x in verbs and verbs.get(x) == verbs.get(y))


def _is_word(keys: tuple[str, ...]) -> bool:
    """Whether the syllables are a word, its last syllable possibly with an attached particle (པའི)."""
    return is_word(keys) or any(is_word((*keys[:-1], stem)) for stem in _particle_stems(keys[-1]))


def _expansion(short: list[str], long: list[str]) -> set[int]:
    """The indices of the syllables of ``long`` that write out a compound of ``short`` (none if ``long``
    is not ``short`` with compounds written out): a nominalizer, a genitive or a la don particle inside
    one of its words, and possibly a nominalizer right after that word (རྣམ་ཐར / རྣམ་པར་ཐར་པ)."""
    if len(long) <= len(short):
        return set()
    inserted: dict[int, list[int]] = {}  # position in short -> the syllables of long added there
    keys = [s.removeprefix("འ") for s in short], [s.removeprefix("འ") for s in long]
    for op, i1, i2, j1, j2 in SequenceMatcher(None, *keys, autojunk=False).get_opcodes():
        if op == "insert":
            inserted[i1] = list(range(j1, j2))
        elif op == "delete" or (
            op == "replace" and not (i2 - i1 == j2 - j1 and all(map(_compound_verb, short[i1:i2], long[j1:j2])))
        ):
            return set()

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
    for b in ends:
        first = inserted.get(b, [])[:1]
        if first and long[first[0]] in _AFTER:
            explained.add(first[0])
    return explained


def _whole_compound(a: list[str], b: list[str]) -> bool:
    """Whether one of ``a`` and ``b`` is the other with compounds written out, and nothing else."""
    short, long = sorted((a, b), key=len)
    return len(short) < len(long) and len(_expansion(short, long)) == len(long) - len(short)
