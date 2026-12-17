"""The volume benchmark (spec story 12): a 6-witness, 1M-character volume in under 10 minutes on CPU.

Opt-in, outside the normal test run: it runs only with ``BOCRITIC_BENCHMARK=1``, and prints the
time of each stage. The volume is ``tests/volume.py``'s (the 6-witness demo repeated to 1M
characters, about 60,000 variant locations). Its copies repeat the same readings, so BoOrtho's and
botok's memoised lookups hit from the second copy on: classification and rules take about 2 s per
copy when nothing is memoised (40 s for the volume at most), not the 3 s the whole volume takes.

    BOCRITIC_BENCHMARK=1 PYTHONPATH=src pytest tests/test_volume_benchmark.py

The run with the real models also needs them, and is skipped without them:

- KenLM: ``BOCRITIC_KENLM``, the path to the KenLM model (a binary, as pydurma-ui's
  ``BoKenlm-syl-wholeskt.q8.binary``);
- ByT5: ``BOCRITIC_BYT5``, the path to a local copy of the spell checker, or else
  ``bocritic.SPELL_CHECKER`` already in the local Hugging Face cache (never downloaded here).
"""

from __future__ import annotations

import os
from pathlib import Path
from time import perf_counter

import pytest

from bocritic import SPELL_CHECKER, Models, propose_edition
from bocritic.timing import stopwatch

from .volume import volume

TARGET_SECONDS = 10 * 60

STAGES = (
    "models",
    "reading",
    "classification",
    "rules",
    "families",
    "weighing",
    "validity",
    "kenlm",
    "byt5",
    "edition",
)

pytestmark = pytest.mark.skipif(
    not os.environ.get("BOCRITIC_BENCHMARK"), reason="the volume benchmark is opt-in: set BOCRITIC_BENCHMARK=1"
)


@pytest.fixture(scope="module")
def big():
    return volume()


def test_a_volume_without_models_runs_in_under_ten_minutes(big, capsys):
    seconds, total, locations = _run(big)

    with capsys.disabled():
        print(_report("without models (KenLM and ByT5 abstain)", big, locations, seconds, total))
    assert total < TARGET_SECONDS


def test_a_volume_with_the_real_models_runs_in_under_ten_minutes(big, capsys):
    models = Models(kenlm=_kenlm(), byt5=_byt5())

    seconds, total, locations = _run(big, models)

    with capsys.disabled():
        print(_report("with the real KenLM and ByT5 models", big, locations, seconds, total))
    assert total < TARGET_SECONDS


def _run(big, models=None):
    started = perf_counter()
    with stopwatch() as seconds:
        edition = propose_edition(big.matrix, big.texts, big.sigla, models=models)
    return seconds, perf_counter() - started, len(edition.notes)


def _kenlm() -> Path:
    pytest.importorskip("kenlm")
    path = os.environ.get("BOCRITIC_KENLM")
    if not path or not Path(path).is_file():
        pytest.skip("no KenLM model: set BOCRITIC_KENLM to its path")
    return Path(path)


def _byt5() -> Path:
    pytest.importorskip("ctranslate2")
    pytest.importorskip("pyewts")
    path = os.environ.get("BOCRITIC_BYT5")
    if path:
        if not Path(path).is_dir():
            pytest.skip(f"BOCRITIC_BYT5 is not a directory: {path}")
        return Path(path)
    huggingface_hub = pytest.importorskip("huggingface_hub")
    repo, _, revision = SPELL_CHECKER.partition("@")
    try:
        return Path(
            huggingface_hub.snapshot_download(
                repo, revision=revision, allow_patterns=["ct2-int8/*"], local_files_only=True
            )
        )
    except Exception:
        pytest.skip(f"no ByT5 spell checker: set BOCRITIC_BYT5, or have {SPELL_CHECKER} in the Hugging Face cache")


def _report(title, big, locations, seconds, total) -> str:
    characters = len(big.texts[0])
    lines = [
        "",
        f"Volume benchmark, {title}: {big.key}, {len(big.sigla)} witnesses, "
        f"{characters:,} characters in the base text, {locations:,} variant locations",
    ]
    for stage in STAGES:
        lines.append(f"  {stage:<15}{seconds[stage]:9.1f} s" if stage in seconds else f"  {stage:<15}{'not run':>11}")
    lines.append(f"  {'other':<15}{total - sum(seconds.values()):9.1f} s")
    lines.append(f"  {'total':<15}{total:9.1f} s   (target {TARGET_SECONDS} s)")
    return "\n".join(lines)
