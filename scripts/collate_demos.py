# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "pydurma @ git+https://github.com/buda-base/pydurma.git@7171dafe148dc9831e5198a5331d9a7acec638de",
#     "fast-diff-match-patch==2.1.0",
#     "regex==2026.12.10",
# ]
# ///
"""Development only: rebuild the demo collation fixtures with buda-base Pydurma.

Collates each demo in ``tests/data/demos`` once and writes two files next to its witness texts:
``matrix.json.gz``, Pydurma's post-processed token matrix, and ``alignment.json.gz``, the same
alignment before Pydurma merges its rows, as pydurma-ui makes it. Both have the sigla and a SHA-256
of each witness text so the tests notice a text that changed after collation. Pydurma is pinned to the commit
pydurma-ui pins and is a dependency of this script only; BoCritic and its tests never import it
(ADR 0005). Run with ``uv run scripts/collate_demos.py [demo ...]``.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from fast_diff_match_patch import diff
from pydurma.aligners.fdmp import FDMPaligner
from pydurma.bo.normalizer_bo import TibetanNormalizer
from pydurma.bo.tokenizer_bo import TibetanTokenizer
from pydurma.encoder import Encoder

PYDURMA = "buda-base/pydurma@7171dafe148dc9831e5198a5331d9a7acec638de"
DEMOS = Path(__file__).resolve().parent.parent / "tests" / "data" / "demos"


def tokenize(texts: list[str]) -> tuple[list[str], list]:
    tokenizer = TibetanTokenizer(Encoder(), TibetanNormalizer())  # one encoder: codes must be comparable
    strings, token_lists = [], []
    for text in texts:  # the raw text, so that the cells' offsets index exactly this string
        string, tokens = tokenizer.tokenize(text)
        strings.append(string)
        token_lists.append(tokens)
    return strings, token_lists


def collate(strings: list[str], token_lists: list) -> list:
    """Pydurma's post-processed matrix (base witness first)."""
    return FDMPaligner().get_alignment_matrix(list(strings), list(token_lists))  # it takes the base out of them


def align(strings: list[str], token_lists: list) -> list:
    """``get_alignment_matrix`` without its last step, which merges rows, as pydurma-ui's
    ``engine.align``: one ``(start, end)`` or ``None`` per witness and row."""
    aligner = FDMPaligner
    cells = [1] * (len(token_lists[0]) + 1)
    cells[0] = 0
    diffs = []
    for string, tokens in zip(strings[1:], token_lists[1:]):
        d = diff(strings[0], string, checklines=0, cleanup=None)
        aligner.fill_cells_per_base_tokens(token_lists[0], tokens, d, cells)
        diffs.append(d)
    matrix: list[list] = [[None] * len(strings) for _ in range(sum(cells))]
    aligner.fill_base_column(matrix, token_lists[0], cells)
    for i, d in enumerate(diffs, start=1):
        aligner.fill_other_column(matrix, i, token_lists[0], token_lists[i], d, cells)
    return [[None if t is None else (t[0], t[1]) for t in row] for row in matrix]


def build(demo: Path) -> None:
    spec = json.loads((demo / "demo.json").read_text(encoding="utf-8"))
    witnesses = spec["witnesses"]
    texts = [(demo / w["file"]).read_bytes().decode("utf-8") for w in witnesses]
    head = {
        "pydurma": PYDURMA,
        "witnesses": [
            {"siglum": w["siglum"], "file": w["file"], "sha256": hashlib.sha256(t.encode("utf-8")).hexdigest()}
            for w, t in zip(witnesses, texts)
        ],
    }
    FDMPaligner.assert_loop = staticmethod(lambda *args: None)  # as pydurma-ui: quadratic otherwise
    strings, token_lists = tokenize(texts)
    for name, rows in (("matrix", collate(strings, token_lists)), ("alignment", align(strings, token_lists))):
        encoded = json.dumps({**head, name: rows}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        (demo / f"{name}.json.gz").write_bytes(gzip.compress(encoded, compresslevel=9, mtime=0))
        print(f"{demo.name}: {len(witnesses)} witnesses, {name} of {len(rows)} rows")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("demos", nargs="*", help="demo keys (default: all in demos.json)")
    keys = parser.parse_args().demos or [d["key"] for d in json.loads((DEMOS / "demos.json").read_text())]
    for key in keys:
        build(DEMOS / key)


if __name__ == "__main__":
    main()
