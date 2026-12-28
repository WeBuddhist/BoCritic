"""Verbs: the forms of one verb, and the pairs of intransitive and transitive verbs.

Carried over from pydurma-ui's classifier with its data (``data/verb_forms.txt``, ``data/verb_pairs.txt``).
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from .segments import TSHEG_RE

_DATA = Path(__file__).parent / "data"


def _verb_lines(name: str) -> list[tuple[int, str]]:
    text = (_DATA / name).read_text(encoding="utf-8")
    return [(n, line) for n, line in enumerate(text.splitlines()) if not line.startswith("#")]


@lru_cache(maxsize=1)
def verb_forms() -> dict[str, int]:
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
    for form, verb in verb_forms().items():
        paradigms.setdefault(verb, set()).add(form)
    out: dict[str, set[tuple[int, bool | None]]] = {}
    for n, line in _verb_lines("verb_pairs.txt"):
        if not line.strip():
            continue
        sides = []
        for side in line.split("\t"):
            forms = {TSHEG_RE.sub("", f.strip()) for f in side.split(",")} - {""}
            verb = verb_forms().get(TSHEG_RE.sub("", side.split(",")[0].strip()), -1)
            sides.append(forms | paradigms.get(verb, set()))
        both = sides[0] & sides[1]
        for transitive, forms in enumerate(sides):
            for form in forms:
                out.setdefault(form, set()).add((n, None if form in both else bool(transitive)))
    return {form: frozenset(pairs) for form, pairs in out.items()}


def same_verb(x: str, y: str) -> bool:
    """Forms of one verb, or of a pair where one is a form of both verbs (སྟིམ's imperative ཐིམ)."""
    forms, pairs = verb_forms(), _verb_pairs()
    if x in forms and forms.get(x) == forms.get(y):
        return True
    lines = {n for n, _ in pairs.get(y, ())}
    return any(n in lines and (t is None or (n, None) in pairs[y]) for n, t in pairs.get(x, ()))


def transitivity_pair(x: str, y: str) -> bool:
    """Whether ``x`` and ``y`` are forms of the intransitive and transitive verbs of a pair (གྱུར / བསྒྱུར)."""
    pairs = _verb_pairs()
    return any(t is not None and (n, not t) in pairs.get(y, ()) for n, t in pairs.get(x, ()))
