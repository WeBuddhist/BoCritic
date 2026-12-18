# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "pydurma @ git+https://github.com/buda-base/pydurma.git@7171dafe148dc9831e5198a5331d9a7acec638de",
#     "fast-diff-match-patch==2.1.0",
#     "regex==2026.12.10",
# ]
# ///
"""Development only: rebuild the demo matrix fixtures with buda-base Pydurma.

Collates each demo in ``tests/data/demos`` once and writes ``matrix.json.gz`` next to its
witness texts: Pydurma's post-processed token matrix, the sigla, and a SHA-256 of each witness
text so the tests notice a text that changed after collation. Pydurma is pinned to the commit
pydurma-ui pins and is a dependency of this script only; BoCritic and its tests never import it
(ADR 0005). Run with ``uv run scripts/collate_demos.py [demo ...]``.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from pydurma.aligners.fdmp import FDMPaligner
from pydurma.bo.normalizer_bo import TibetanNormalizer
from pydurma.bo.tokenizer_bo import TibetanTokenizer
from pydurma.encoder import Encoder

PYDURMA = "buda-base/pydurma@7171dafe148dc9831e5198a5331d9a7acec638de"
DEMOS = Path(__file__).resolve().parent.parent / "tests" / "data" / "demos"


def collate(texts: list[str]) -> list:
    """Pydurma's post-processed matrix, collated as pydurma-ui does (base witness first)."""
    tokenizer = TibetanTokenizer(Encoder(), TibetanNormalizer())  # one encoder: codes must be comparable
    strings, token_lists = [], []
    for text in texts:  # the raw text, so that the cells' offsets index exactly this string
        string, tokens = tokenizer.tokenize(text)
        strings.append(string)
        token_lists.append(tokens)
    FDMPaligner.assert_loop = staticmethod(lambda *args: None)  # as pydurma-ui: quadratic otherwise
    return FDMPaligner().get_alignment_matrix(strings, token_lists)


def build(demo: Path) -> None:
    spec = json.loads((demo / "demo.json").read_text(encoding="utf-8"))
    witnesses = spec["witnesses"]
    texts = [(demo / w["file"]).read_bytes().decode("utf-8") for w in witnesses]
    matrix = collate(texts)
    fixture = {
        "pydurma": PYDURMA,
        "witnesses": [
            {"siglum": w["siglum"], "file": w["file"], "sha256": hashlib.sha256(t.encode("utf-8")).hexdigest()}
            for w, t in zip(witnesses, texts)
        ],
        "matrix": matrix,
    }
    encoded = json.dumps(fixture, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    (demo / "matrix.json.gz").write_bytes(gzip.compress(encoded, compresslevel=9, mtime=0))
    print(f"{demo.name}: {len(witnesses)} witnesses, {len(matrix)} rows")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("demos", nargs="*", help="demo keys (default: all in demos.json)")
    keys = parser.parse_args().demos or [d["key"] for d in json.loads((DEMOS / "demos.json").read_text())]
    for key in keys:
        build(DEMOS / key)


if __name__ == "__main__":
    main()
