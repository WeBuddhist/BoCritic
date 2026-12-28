"""A volume-sized collation for the benchmark, made from a demo collation without Pydurma.

pydurma-ui measured a volume at about 6 witnesses, 1M characters each and 53,000 variant
locations. The 6-witness demo ``zab-mo-nang-don`` (54k characters, 3,165 locations) repeated
until its base text reaches 1M characters comes close: each witness's text is the demo's
repeated, and the matrix and alignment are the demo's repeated with every cell moved to its copy of the text.
"""

from __future__ import annotations

from .demos import Demo, load_demo

VOLUME_DEMO = "zab-mo-nang-don"
VOLUME_CHARACTERS = 1_000_000


def volume(demo: Demo | None = None, characters: int = VOLUME_CHARACTERS) -> Demo:
    """``demo`` (by default ``zab-mo-nang-don``) repeated until its base text has at least
    ``characters`` characters."""
    demo = demo or load_demo(VOLUME_DEMO)
    copies = -(-characters // len(demo.texts[0]))
    lengths = [len(text) for text in demo.texts]
    matrix, alignment = (
        [
            [None if cell is None else _moved(cell, copy * length) for cell, length in zip(row, lengths)]
            for copy in range(copies)
            for row in rows
        ]
        for rows in (demo.matrix, demo.alignment)
    )
    texts = [text * copies for text in demo.texts]
    return Demo(f"{demo.key}×{copies}", matrix, alignment, texts, list(demo.sigla))


def _moved(cell: list, offset: int) -> list:
    start, end, *rest = cell
    return [start + offset, end + offset, *rest]
