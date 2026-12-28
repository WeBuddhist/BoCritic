"""Load pydurma-ui's demo collations from ``tests/data/demos`` (see the README there).

The matrices and alignments were made once by ``scripts/collate_demos.py``; nothing here imports Pydurma.
"""

from __future__ import annotations

import gzip
import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from bocritic import CriticalEdition

DEMOS_DIR = Path(__file__).parent / "data" / "demos"
DEMOS = tuple(d["key"] for d in json.loads((DEMOS_DIR / "demos.json").read_text(encoding="utf-8")))


@dataclass(frozen=True)
class Demo:
    key: str
    matrix: list
    alignment: list
    texts: list[str]
    sigla: list[str]

    def witness_text(self, column: int, rows: tuple[int, ...]) -> str:
        """What one witness has over the given matrix rows, cut from its original text."""
        cells = [self.matrix[row][column] for row in rows]
        return "".join(self.texts[column][c[0] : c[1]] for c in cells if c is not None)


def load_demo(key: str) -> Demo:
    folder = DEMOS_DIR / key
    witnesses = json.loads((folder / "demo.json").read_text(encoding="utf-8"))["witnesses"]
    texts = [(folder / w["file"]).read_bytes().decode("utf-8") for w in witnesses]
    matrix, alignment = (_fixture(folder / f"{name}.json.gz") for name in ("matrix", "alignment"))
    current = [(w["siglum"], hashlib.sha256(t.encode("utf-8")).hexdigest()) for w, t in zip(witnesses, texts)]
    if any([(w["siglum"], w["sha256"]) for w in f["witnesses"]] != current for f in (matrix, alignment)):
        raise AssertionError(f"{key}: the witnesses changed since collation; rerun scripts/collate_demos.py")
    return Demo(key, matrix["matrix"], alignment["alignment"], texts, [w["siglum"] for w in witnesses])


def _fixture(path: Path) -> dict:
    return json.loads(gzip.decompress(path.read_bytes()))


def summarize(edition: CriticalEdition) -> dict:
    """The golden summary of a run: its witness families, how many locations, and how many of each
    resolution tag and of each difference class (a location's class is its most substantive reading's)."""
    tags = Counter(note.tag.value for note in edition.notes)
    classes = Counter(note.difference_class for note in edition.notes)
    return {
        "families": [list(f) for f in edition.families],
        "locations": len(edition.notes),
        "by_tag": dict(sorted(tags.items())),
        "by_class": dict(sorted(classes.items())),
    }
