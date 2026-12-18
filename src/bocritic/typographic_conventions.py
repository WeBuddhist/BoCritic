"""Typographic conventions: the edition-wide rules for tsheg, shad and spacing.

Copied from pydurma-ui (``pydurma_ui/collation/typography.py``, MIT), with all four conventions
always on. The critical text comes in parts (the base text between locations and the proposals);
each part is set with its neighbours' characters as context, so that a convention across two
parts applies once: a tsheg added after ང goes with the ང, a space in a double shad with the
first shad, and a tsheg dropped before a shad from its own part.
"""

from __future__ import annotations

TSHEG, SHAD = "་", "།"
NBSP_TSHEG, NYIS_SHAD = "༌", "༎"
NGA = "ང"

CONVENTIONS = {
    "tsheg_chars": "One tsheg and one shad: ༌ is ་, ༎ is །།",
    "nga_tsheg": "A tsheg between ང and a shad: ང་།",
    "no_tsheg_shad": "No other tsheg before a shad: ཀ།",
    "nyis_shad": "A space in a double shad: ། །",
}
CONTEXT = 3  # characters of the neighbouring parts


def _set(text: str, before: str, after: str, conventions: set[str]) -> str:
    unify = "tsheg_chars" in conventions

    def is_tsheg(c: str) -> bool:
        return c == TSHEG or (unify and c == NBSP_TSHEG)

    def is_shad(c: str) -> bool:
        return c == SHAD or (unify and c == NYIS_SHAD)

    s = before + text + after
    out = []
    for j in range(len(before), len(before) + len(text)):
        c = s[j]
        nxt = s[j + 1] if j + 1 < len(s) else ""
        if is_tsheg(c) and "no_tsheg_shad" in conventions:
            k = j
            while k < len(s) and is_tsheg(s[k]):
                k += 1
            start = j
            while start > 0 and is_tsheg(s[start - 1]):
                start -= 1
            if k < len(s) and is_shad(s[k]) and (start == 0 or s[start - 1] != NGA):
                continue
        if unify and c == NBSP_TSHEG:
            c = TSHEG
        elif unify and c == NYIS_SHAD:
            c = SHAD + (" " if "nyis_shad" in conventions else "") + SHAD
        if c == NGA and is_shad(nxt) and "nga_tsheg" in conventions:
            c += TSHEG
        elif is_shad(s[j]) and is_shad(nxt) and "nyis_shad" in conventions:
            c += " "
        out.append(c)
    return "".join(out)


def apply(parts: list[str], conventions: list[str] | None = None) -> list[str]:
    """The parts of a text, set by the conventions (all of them by default)."""
    wanted = set(CONVENTIONS if conventions is None else conventions)
    if not wanted:
        return parts
    joined = "".join(parts)
    out, at = [], 0
    for part in parts:
        before = joined[max(0, at - CONTEXT) : at]
        after = joined[at + len(part) : at + len(part) + CONTEXT]
        out.append(_set(part, before, after, wanted))
        at += len(part)
    return out
