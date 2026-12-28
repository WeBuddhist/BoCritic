"""Whether syllables make a word, from botok's dictionary.

pydurma-ui reads its own copy of botok's word lists (``words_bo.txt``, ``particles_bo.txt``);
BoCritic keeps no word lists of its own (ADR 0002) and asks botok's trie, which botok builds
from the same general dialect pack (with the words' inflected forms).
"""

from __future__ import annotations

import contextlib
import io
import threading
import warnings
from collections.abc import Iterator
from functools import lru_cache
from typing import Any

MAX_WORD = 6  # syllables

_ONE_AT_A_TIME = threading.RLock()


@contextlib.contextmanager
def quietly() -> Iterator[None]:
    """Run botok, BoOrtho (which runs botok) or bophono without its notices, warnings and prints, and one
    thread at a time: botok's tokenizer keeps the text it works on, and what is silenced is the process's."""
    with _ONE_AT_A_TIME, warnings.catch_warnings(), contextlib.redirect_stdout(io.StringIO()):
        warnings.simplefilter("ignore")
        yield


@lru_cache(maxsize=1)
def tokenizer() -> Any:
    """botok's word tokenizer on its general dialect pack (built once)."""
    with quietly():
        from botok import WordTokenizer

        return WordTokenizer()


def _trie() -> Any:
    return tokenizer().tok.trie


@lru_cache(maxsize=65536)
def is_word(syllables: tuple[str, ...]) -> bool:
    """Whether the syllables (without tsheg) are a word in botok's dictionary."""
    return bool(syllables) and bool(_trie().has_word(list(syllables))["exists"])
