"""ByT5 fluency: how likely the spell checker (``BDRC/Bo-Spell-Checker``) is to leave a reading's
segment unchanged, a relative weigher scaled like KenLM's fit: the best reading gets 100 and the
others fall off by a factor of 10 per unit of log10 behind.

The spell checker also corrects each reading's segment once; when the correction is the segment
with another reading in place, it endorses that reading.
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Any, Sequence

from .result import WeigherScore
from .scoring import SpellChecker
from .tibetan import syllables
from .weigher import InContext


# The model card's spell checker, pinned to the revision BoCritic was tested against.
SPELL_CHECKER = "BDRC/Bo-Spell-Checker@ccff7f4c2c008301288f5f881c7740e5e4c56a28"

# The spell checker was trained on segments of at most 380 bytes in Wylie.
MAX_WYLIE_BYTES = 380

_CT2 = "ct2-int8"  # the CTranslate2 int8 conversion in the model repository
_EOS = "</s>"
_MARKS = "་། \t\r\n"  # set aside at either end of a segment, as the model card does
_BATCH = 32


class ByT5Scorer:
    """The ByT5 spell checker (CTranslate2 int8, on CPU) behind the scoring interface.

    It reads Wylie, as it was trained: each text's marks at either end (tsheg, shad, spaces) are
    set aside and put back. ``score`` is the log10 probability that it leaves a text unchanged.
    """

    def __init__(self, translator: Any, name: str) -> None:
        import pyewts

        self._translator = translator
        self._ewts = pyewts.pyewts()
        self.model = name

    @classmethod
    def load(cls, where: str | os.PathLike[str]) -> ByT5Scorer:
        """Load the spell checker from a local copy of the model repository (or its ``ct2-int8``
        directory), or else from Hugging Face: ``repo`` or ``repo@revision``. Hugging Face reads
        the token from ``HF_TOKEN`` or a stored login."""
        try:
            import ctranslate2
            import pyewts  # noqa: F401
        except ImportError as error:
            raise ImportError(
                "The ByT5 spell checker needs CTranslate2 and pyewts: install BoCritic with the 'models'"
                " extra (pip install 'bocritic[models]')"
            ) from error
        path = Path(where)
        if path.is_dir():
            name = _local_name(path)
            if (path / _CT2).is_dir():
                path = path / _CT2
        else:
            from huggingface_hub import snapshot_download

            repo, _, revision = str(where).partition("@")
            snapshot = Path(snapshot_download(repo, revision=revision or None, allow_patterns=[f"{_CT2}/*"]))
            name = f"{repo}@{snapshot.name}"  # Hugging Face's snapshots are named by their commit
            path = snapshot / _CT2
        return cls(ctranslate2.Translator(str(path), device="cpu", compute_type="int8"), name)

    def score(self, texts: Sequence[str]) -> list[float | None]:
        sources = [_source(w) for w in self._wylie(texts)]
        readable = [s for s in sources if s is not None]
        results = iter(
            self._translator.score_batch(readable, [_identity(s) for s in readable], max_batch_size=_BATCH)
            if readable
            else []
        )
        return [None if s is None else sum(next(results).log_probs) / math.log(10) for s in sources]

    def correct(self, texts: Sequence[str]) -> list[str | None]:
        """Each text as the spell checker corrects it (model card: beam 3, no repetition penalty,
        since the space is the commonest Wylie token)."""
        cores = [_core(text) for text in texts]
        sources = [_source(w) for w in self._wylie(texts)]
        readable = [s for s in sources if s is not None]
        results = iter(
            self._translator.translate_batch(
                readable,
                beam_size=3,
                repetition_penalty=1.0,
                max_decoding_length=int(max(map(len, readable)) * 1.6),
                max_batch_size=_BATCH,
            )
            if readable
            else []
        )
        corrected: list[str | None] = []
        for (head, _, tail), source in zip(cores, sources):
            if source is None:
                corrected.append(None)
            else:
                fixed = self._ewts.toUnicode(_text(next(results).hypotheses[0])).rstrip(_MARKS)
                corrected.append(head + fixed + tail)
        return corrected

    def _wylie(self, texts: Sequence[str]) -> list[str | None]:
        """Each text's core in Wylie, or ``None`` when the spell checker cannot read it: nothing but
        marks, no round trip back to the same Tibetan, or longer than it was trained on."""
        out: list[str | None] = []
        for text in texts:
            _, core, _ = _core(text)
            wylie = self._ewts.toWylie(core) if core else ""
            fits = len(wylie.encode("utf-8")) <= MAX_WYLIE_BYTES
            out.append(wylie if core and fits and self._ewts.toUnicode(wylie) == core else None)
        return out


def _local_name(path: Path) -> str:
    """``repo@commit`` for a snapshot in Hugging Face's cache (``models--BDRC--Bo-Spell-Checker/
    snapshots/<commit>``), else the path itself."""
    snapshot = path.parent if path.name == _CT2 else path
    cached = snapshot.parent.parent.name
    if snapshot.parent.name == "snapshots" and cached.startswith("models--"):
        return f"{cached.removeprefix('models--').replace('--', '/')}@{snapshot.name}"
    return str(path)


def _core(text: str) -> tuple[str, str, str]:
    """The marks before the text, the text, and the marks after it."""
    core = text.strip(_MARKS)
    head = text[: len(text) - len(text.lstrip(_MARKS))]
    return head, core, text[len(head) + len(core) :]


def _source(wylie: str | None) -> list[str] | None:
    """ByT5's tokens are the text's UTF-8 bytes, each as the character of that code point, closed
    by ``</s>`` (what the ByT5 tokenizer gives, so the tokenizer itself is not needed)."""
    return None if wylie is None else [chr(b) for b in wylie.encode("utf-8")] + [_EOS]


def _text(tokens: Sequence[str]) -> str:
    """The text of ByT5 tokens, special tokens (``</s>``, ``<pad>``, ``<unk>``) left out."""
    return bytes(ord(t) for t in tokens if len(t) == 1 and ord(t) < 256).decode("utf-8", errors="ignore")


def _identity(source: list[str]) -> list[str]:
    """The target that leaves the source unchanged.

    Unverified (to check on the first run with the real model): CTranslate2's ``score_batch``
    is taken to add the decoder's start token and close the target with ``</s>`` itself, as
    translation does, so the target is the source without its ``</s>`` and ``</s>`` is still
    scored (the result's tokens then end with ``</s>``). If the real model's result tokens
    do not end with ``</s>``, return ``source`` unchanged here.
    """
    return source[:-1]


class ByT5Weigher:
    """Scores each reading by the spell checker's fluency of its segment with the reading in
    place; abstains on a reading with no syllable and on a segment the spell checker cannot read."""

    name = "byt5"

    def __init__(self, checker: SpellChecker) -> None:
        self.checker = checker

    def weigh(self, locations: Sequence[InContext]) -> list[list[WeigherScore]]:
        texts, placed = _segments(locations)
        scored = self.checker.score(texts) if texts else []
        return [self._scaled([None if p is None else scored[p] for p in places]) for places in placed]

    def endorse(self, locations: Sequence[InContext]) -> list[list[tuple[str, ...]]]:
        texts, placed = _segments(locations)
        corrected = self.checker.correct(texts) if texts else []
        endorsed = []
        for location, places in zip(locations, placed):
            segments = [location.left + reading + location.right for reading in location.readings]
            endorsed.append(
                [
                    tuple(
                        source
                        for source, p in zip(location.readings, places)
                        if source != target and p is not None and corrected[p] == segment
                    )
                    for target, segment in zip(location.readings, segments)
                ]
            )
        return endorsed

    def _scaled(self, fluencies: list[float | None]) -> list[WeigherScore]:
        best = max((f for f in fluencies if f is not None), default=0.0)
        return [WeigherScore(self.name, None if f is None else 100 * 10 ** (f - best), f) for f in fluencies]


def _segments(locations: Sequence[InContext]) -> tuple[list[str], list[list[int | None]]]:
    """Every segment with a reading in place, the whole batch for one call, and per location where
    each reading's segment is in it (``None`` for a reading with no syllable)."""
    texts: list[str] = []
    placed: list[list[int | None]] = []
    for location in locations:
        placed.append([])
        for reading in location.readings:
            if syllables(reading):
                placed[-1].append(len(texts))
                texts.append(location.left + reading + location.right)
            else:
                placed[-1].append(None)
    return texts, placed
