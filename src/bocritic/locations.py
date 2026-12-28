"""Location finder: turns an alignment into variant locations, one per change.

The alignment is plain data (ADR 0009): one row per aligned position, one cell per witness, base
witness in column 0, each cell the ``(start, end)`` span of a token in that witness's text or
``None`` for a gap. Rows the aligner matched can still differ in their original text, so rows are
compared on the text itself.

Moved from pydurma-ui (``pydurma_ui/collation/engine.py``, ``find_locations``, MIT).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

from .reader import Span, VariantLocation, group

# Bumped when the locations found for the same alignment change.
LOCATIONS_VERSION = "6"

# A syllable (or ༴) and its tsheg, or a shad (། །, ༎, ༑...); whitespace and head marks (yig mgo
# with its shads: ༄༅། །) are between them.
_TOKEN = re.compile(
    r"(?P<head>[\u0f01-\u0f0a][\u0f01-\u0f0a\s\u0f0d-\u0f12\u0f14]*)"
    r"|(\u0f34|[^\s\u0f01-\u0f14\u0f34]+)[\u0f0b\u0f0c]*"
    r"|[\u0f0d-\u0f12\u0f14](?:\s*[\u0f0d-\u0f12\u0f14])*"
)
_SHAD = "།"


def validate_alignment(rows: Sequence[Sequence[Span | None]], texts: Sequence[str], sigla: Sequence[str]) -> None:
    """Fail at once, with a clear message, when the alignment and the texts don't match. Every
    witness's cells must cover its whole text in order: text outside them would be lost silently."""
    if len(texts) != len(sigla):
        raise ValueError(f"{len(sigla)} sigla for {len(texts)} texts")
    ends = [0] * len(texts)
    for index, row in enumerate(rows):
        if len(row) != len(texts):
            raise ValueError(f"row {index} has {len(row)} cells for {len(texts)} witnesses")
        for witness, cell in enumerate(row):
            if cell is None:
                continue
            start, end = cell
            if start != ends[witness] or end < start:
                raise ValueError(
                    f"row {index}, witness {sigla[witness]}: cell {(start, end)} does not follow on from "
                    f"the text before it, which ends at {ends[witness]}"
                )
            ends[witness] = end
    for siglum, end, text in zip(sigla, ends, texts):
        if end != len(text):
            raise ValueError(f"witness {siglum}: the alignment ends at {end}, its text at {len(text)}")


@dataclass
class _Run:
    """The rows ``[row_start, row_end)`` and each witness's text over them (several locations can
    come from one run); an empty span ``(p, p)`` is where the text would go."""

    row_start: int
    row_end: int
    spans: list[Span]


LONG_RUN = 300  # rows; a run this long is cut where only witnesses without text there differ


def find_locations(rows: Sequence[Sequence[Span | None]], texts: Sequence[str]) -> list[VariantLocation]:
    """The variant locations: runs of consecutive rows that differ, each split again on its
    syllables (see ``_split``). A long run, typically a witness missing a long passage, is first
    cut into the rows where only witnesses without text differ (one omission) and the others."""
    found: list[_Run] = []
    for run in _runs(rows, texts):
        if run.row_end - run.row_start < LONG_RUN:
            found += _split(run, texts)
            continue
        for piece, omission in _omissions(run, rows, texts):
            found += [piece] if omission else _split(piece, texts)
    return [
        VariantLocation(
            rows=tuple(range(run.row_start, run.row_end)),
            readings=group([text[s:e] for text, (s, e) in zip(texts, run.spans)]),
            spans=tuple(run.spans),
        )
        for run in found
    ]


def _omissions(run: _Run, rows: Sequence[Sequence[Span | None]], texts: Sequence[str]) -> list[tuple[_Run, bool]]:
    """The run cut into stretches of rows where the witnesses missing most of the run have nothing and
    the others agree with the base (an omission) and stretches of other differences; (stretch, is an
    omission)."""
    base_length = run.spans[0][1] - run.spans[0][0]
    missing = {w for w, (s, e) in enumerate(run.spans) if 2 * (e - s) < base_length}

    def omitted(row: Sequence[Span | None]) -> bool:
        if row[0] is None:
            return False
        base = texts[0][row[0][0] : row[0][1]]
        return all(w in missing if c is None else texts[w][c[0] : c[1]] == base for w, c in enumerate(row))

    sub = [rows[r] for r in range(run.row_start, run.row_end)]
    starts = [s for s, _ in run.spans]
    out: list[tuple[_Run, bool]] = []
    for kind, stretch in _stretches(sub, starts, omitted):
        stretch.row_start += run.row_start
        stretch.row_end += run.row_start
        out.append((stretch, kind))
    return out


def _stretches(rows: Sequence[Sequence[Span | None]], cursor: list[int], key) -> list[tuple[Any, _Run]]:
    """Consecutive rows with the same ``key(row)``, as (key, run over them); ``cursor`` is
    where each witness's text starts."""
    cursor = list(cursor)
    out: list[tuple[Any, _Run]] = []
    for r, row in enumerate(rows):
        k = key(row)
        if not out or out[-1][0] != k:
            out.append((k, _Run(r, r + 1, [(c, c) for c in cursor])))
        run = out[-1][1]
        run.row_end = r + 1
        for w, c in enumerate(row):
            if c is not None:
                start = run.spans[w][0] if run.spans[w][1] > run.spans[w][0] else c[0]
                run.spans[w] = (start, c[1])
                cursor[w] = c[1]
    return out


def _runs(rows: Sequence[Sequence[Span | None]], texts: Sequence[str]) -> list[_Run]:
    n = len(texts)
    cursor = [0] * n  # end of the last token seen, per witness
    runs: list[_Run] = []
    current: _Run | None = None
    for r, row in enumerate(rows):
        cell_texts = [texts[w][c[0] : c[1]] if c is not None else "" for w, c in enumerate(row)]
        differs = any(t != cell_texts[0] for t in cell_texts[1:])
        if differs:
            if current is None:
                current = _Run(r, r + 1, [(cursor[w], cursor[w]) for w in range(n)])
            current.row_end = r + 1
        elif current is not None:
            runs.append(current)
            current = None
        for w, c in enumerate(row):
            if c is not None:
                if differs and current is not None:
                    start = current.spans[w][0] if current.spans[w][1] > current.spans[w][0] else c[0]
                    current.spans[w] = (start, c[1])
                cursor[w] = c[1]
    if current is not None:
        runs.append(current)
    return runs


def _split(run: _Run, texts: Sequence[str]) -> list[_Run]:
    """Split a run of differing rows on the syllables that every witness has in common there
    (the alignment can pair them off differently), and separate the punctuation, whitespace and
    yig mgo around the changed syllables, so that each location shows one change."""
    n = len(texts)
    # per witness: (start, end with the tsheg, key) of each syllable and shad; all shads have
    # the same key, so that a shad every witness has (whatever its form) splits the run too
    tokens = [
        [(m.start(), m.end(), m[2] or _SHAD) for m in _TOKEN.finditer(texts[w], s, e) if not m["head"]]
        for w, (s, e) in enumerate(run.spans)
    ]
    keys = [[key for *_, key in tokens[w]] for w in range(n)]
    shared: dict[int, list[int]] = {i: [i] for i in range(len(keys[0]))}  # base token -> index per witness
    for w in range(1, n):
        matched = {
            i + k: j + k
            for i, j, size in SequenceMatcher(None, keys[0], keys[w], autojunk=False).get_matching_blocks()
            for k in range(size)
        }
        shared = {i: [*js, matched[i]] for i, js in shared.items() if i in matched}

    pieces: list[list[Span]] = []
    cursor = [s for s, _ in run.spans]
    for js in shared.values():
        starts = [tokens[w][j][0] for w, j in enumerate(js)]
        ends = [tokens[w][j][1] for w, j in enumerate(js)]
        pieces += _gap(texts, tokens, cursor, starts)
        pieces.append(list(zip(starts, ends, strict=True)))
        cursor = ends
    pieces += _gap(texts, tokens, cursor, [e for _, e in run.spans])
    kept: list[list[Span]] = []
    for spans in pieces:
        if len({texts[w][a:b] for w, (a, b) in enumerate(spans)}) == 1:
            continue
        # additions at the same point of the base are one location (decisions are anchored on the base span)
        if kept and kept[-1][0] == spans[0] and spans[0][0] == spans[0][1]:
            kept[-1] = [(a, d) for (a, _), (_, d) in zip(kept[-1], spans, strict=True)]
        else:
            kept.append(spans)
    return [_Run(run.row_start, run.row_end, spans) for spans in kept]


def _gap(texts: Sequence[str], tokens: list, start: list[int], end: list[int]) -> list[list[Span]]:
    """The text between two shared tokens (or the run's ends): the leading punctuation, the
    syllables, the trailing punctuation."""
    lead, core, trail = [], [], []
    for w in range(len(texts)):
        inside = [t for t in tokens[w] if start[w] <= t[0] and t[1] <= end[w] and t[2] != _SHAD]
        if inside:
            a, b = inside[0][0], inside[-1][1]
        else:
            a = b = start[w]
        lead.append((start[w], a))
        core.append((a, b))
        trail.append((b, end[w]))
    return [lead, core, trail]
