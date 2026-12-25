"""ByT5 fluency: how likely the spell checker (``BDRC/Bo-Spell-Checker``) is to leave a reading's
segment unchanged, a relative weigher scaled like KenLM's fit: the best reading gets 100 and the
others fall off by a factor of 10 per unit of log10 behind.

The spell checker also corrects each reading's segment once; when the correction is the segment
with another reading in place, it endorses that reading.
"""

from __future__ import annotations

import http.client
import json
import math
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Sequence, TypeVar

from .result import WeigherScore
from .scoring import SpellChecker
from .tibetan import syllables
from .weigher import InContext, scaled_to_best

# The model card's spell checker, pinned to the revision BoCritic was tested against.
SPELL_CHECKER = "BDRC/Bo-Spell-Checker@ccff7f4c2c008301288f5f881c7740e5e4c56a28"

# The spell checker was trained on segments of at most 380 bytes in Wylie.
MAX_WYLIE_BYTES = 380

_CT2 = "ct2-int8"  # the CTranslate2 int8 conversion in the model repository
_EOS = "</s>"
_MARKS = "་། \t\r\n"  # set aside at either end of a segment, as the model card does
_BATCH = 32
_T = TypeVar("_T")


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
    def load(cls, where: str | os.PathLike[str]) -> ByT5Scorer | RemoteByT5Scorer:
        """Load the spell checker from a local copy of the model repository (or its ``ct2-int8``
        directory), or else from Hugging Face: ``repo`` or ``repo@revision``. Hugging Face reads
        the token from ``HF_TOKEN`` or a stored login. An ``http(s)://`` URL uses the spell checker
        service instead (``RemoteByT5Scorer``): nothing is loaded here."""
        if str(where).startswith(("http://", "https://")):
            return RemoteByT5Scorer(str(where))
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


class SpellCheckerUnavailable(RuntimeError):
    """The spell checker service did not answer, after every attempt."""


class RemoteByT5Scorer:
    """The spell checker as a service (the ``/score`` route of the ``tispell-byt5`` app on Modal,
    from BoSpell-web): the same model's scores, computed elsewhere, so no model is loaded here.

    ``POST <url>/score`` (and ``<url>/correct``, for endorsements, where the service has it) with
    ``{"texts": [...]}``; the bearer token, if the service needs one, comes from ``BOCRITIC_BYT5_TOKEN``.

    A request is tried ``attempts`` times, waiting up to ``timeout`` seconds each time, before
    ``SpellCheckerUnavailable`` is raised. A request the service refuses (a wrong token, an unknown
    route) is not tried again.
    """

    _PER_REQUEST = 256
    _PAUSE = 2.0  # seconds before the second attempt, doubled before each one after

    def __init__(self, url: str, token: str | None = None, timeout: float = 120.0, attempts: int = 3) -> None:
        self.url = url.rstrip("/")
        self.token = os.environ.get("BOCRITIC_BYT5_TOKEN", "") if token is None else token
        self.timeout = timeout
        self.attempts = attempts
        self.model = self._request("health", None, lambda body: str(body["model"]))

    def _request(self, route: str, texts: Sequence[str] | None, read: Callable[[Any], _T]) -> _T:
        """What ``read`` takes from the answer; an answer it cannot read is a failed attempt."""
        for attempt in range(1, self.attempts + 1):
            try:
                return read(self._send(route, texts))
            except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError) as error:
                refused = isinstance(error, urllib.error.HTTPError) and _is_refusal(error.code)
                if refused or attempt == self.attempts:
                    tried = f"{attempt} attempt{'s' if attempt > 1 else ''}"
                    raise SpellCheckerUnavailable(
                        f"the spell checker service failed at /{route} after {tried}: {error}"
                    ) from error
                time.sleep(self._PAUSE * 2 ** (attempt - 1))
        raise ValueError("attempts must be at least 1")

    def _send(self, route: str, texts: Sequence[str] | None) -> Any:
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        data = None if texts is None else json.dumps({"texts": list(texts)}).encode("utf-8")
        request = urllib.request.Request(f"{self.url}/{route}", data=data, headers=headers)
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    def _batched(self, route: str, key: str, texts: Sequence[str]) -> list:
        out: list = []
        for i in range(0, len(texts), self._PER_REQUEST):
            batch = texts[i : i + self._PER_REQUEST]

            def results(body: Any, expected: int = len(batch)) -> list:
                if len(body[key]) != expected:
                    raise ValueError(f"{len(body[key])} results for {expected} texts")
                return body[key]

            out += self._request(route, batch, results)
        return out

    def score(self, texts: Sequence[str]) -> list[float | None]:
        return self._batched("score", "scores", texts)

    def correct(self, texts: Sequence[str]) -> list[str | None]:
        return self._batched("correct", "corrected", texts)


def _is_refusal(status: int) -> bool:
    """Whether the service will refuse the same request again: a client error other than a timeout
    (408) or too many requests (429)."""
    return 400 <= status < 500 and status not in (408, 429)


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

    def __init__(self, checker: SpellChecker, endorses: bool = False) -> None:
        self.checker = checker
        # Endorsing runs a full correction of every segment: much slower than scoring alone.
        self.endorses = endorses

    def weigh(self, locations: Sequence[InContext]) -> list[list[WeigherScore]]:
        texts, placed = _segments(locations)
        scored = self.checker.score(texts) if texts else []
        return [scaled_to_best(self.name, [None if p is None else scored[p] for p in places]) for places in placed]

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
