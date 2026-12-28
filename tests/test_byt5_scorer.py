import math
import sys
import types

import pytest

from bocritic import Collation, Models, propose_edition

from .collation import collation

pytest.importorskip("pyewts")

LN10 = math.log(10)


def fake_runtime(monkeypatch, tmp_path, fluency=None, corrections=None):
    """Stand-ins for huggingface_hub and CTranslate2: the model leaves a Wylie text unchanged
    with the log10 probability ``fluency`` gives it (0 by default) and corrects it as
    ``corrections`` says. Returns the record of every call."""
    fluency = fluency or {}
    corrections = corrections or {}
    calls = types.SimpleNamespace(downloads=[], translators=[], scored=[], translated=[])

    def snapshot_download(repo_id, revision=None, allow_patterns=None):
        calls.downloads.append((repo_id, revision, allow_patterns))
        return str(tmp_path / "snapshots" / "c0ffee")

    class Translator:
        def __init__(self, path, device, compute_type):
            calls.translators.append((path, device, compute_type))

        def score_batch(self, source, target, **options):
            calls.scored.append((source, target))
            return [
                types.SimpleNamespace(
                    tokens=t + ["</s>"], log_probs=[LN10 * fluency.get("".join(s[:-1]), 0.0)] + [0.0] * len(t)
                )
                for s, t in zip(source, target)
            ]

        def translate_batch(self, source, **options):
            calls.translated.append((source, options))
            return [
                types.SimpleNamespace(hypotheses=[list(corrections.get("".join(s[:-1]), "".join(s[:-1])))])
                for s in source
            ]

    monkeypatch.setitem(sys.modules, "huggingface_hub", types.SimpleNamespace(snapshot_download=snapshot_download))
    monkeypatch.setitem(sys.modules, "ctranslate2", types.SimpleNamespace(Translator=Translator))
    return calls


def byt5(note):
    return [(r.text, r.score.weight("byt5")) for r in note.readings]


def test_the_spell_checker_is_downloaded_from_hugging_face_and_scores_the_identity_output_of_each_segment_in_wylie(
    monkeypatch, tmp_path
):
    calls = fake_runtime(monkeypatch, tmp_path, fluency={"ka ta ga": -2, "ka tha ga": -1})
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཏ་", "ཐ་"), ("ག།", "ག།"))

    edition = propose_edition(
        Collation.from_matrix(matrix, texts, ["A", "B"]), models=Models(byt5="BDRC/Bo-Spell-Checker@c0f")
    )

    assert calls.downloads == [("BDRC/Bo-Spell-Checker", "c0f", ["ct2-int8/*"])]
    assert calls.translators == [(str(tmp_path / "snapshots" / "c0ffee" / "ct2-int8"), "cpu", "int8")]
    assert edition.stamp.models == ("byt5:BDRC/Bo-Spell-Checker@c0ffee",)
    # one byte per token, the source closed by </s>; the target is the source, unchanged
    assert calls.scored == [
        ([[*"ka ta ga", "</s>"], [*"ka tha ga", "</s>"]], [[*"ka ta ga"], [*"ka tha ga"]]),
    ]
    [note] = edition.notes
    assert byt5(note) == [("ཏ་", pytest.approx(10)), ("ཐ་", 100)]


def test_the_spell_checker_abstains_on_a_segment_that_fails_the_round_trip_to_wylie_or_is_over_380_wylie_bytes(
    monkeypatch, tmp_path
):
    calls = fake_runtime(monkeypatch, tmp_path)
    precomposed_gha = "གྷ་"  # Wylie g+ha comes back as ག + ྷ
    matrix, texts = collation(("ཀ་", "ཀ་", "ཀ་", "ཀ་"), ("ཏ་", precomposed_gha, "ཏ་" * 126, "ཏ་" * 125), ("ག།",) * 4)

    models = Models(byt5="BDRC/Bo-Spell-Checker", byt5_endorse=True)
    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C", "D"]), models=models).notes

    # "ka " + "ta " * 126 + "ga" is 383 bytes, with 125 it is 380
    assert byt5(note) == [("ཏ་", 100), (precomposed_gha, None), ("ཏ་" * 126, None), ("ཏ་" * 125, 100)]
    [(sources, _)] = calls.scored
    assert ["".join(s[:-1]) for s in sources] == ["ka ta ga", "ka " + "ta " * 125 + "ga"]
    [(sources, _)] = calls.translated
    assert len(sources) == 2


def test_the_spell_checker_corrects_with_beam_3_and_no_repetition_penalty_and_its_correction_endorses_a_reading(
    monkeypatch, tmp_path
):
    calls = fake_runtime(monkeypatch, tmp_path, corrections={"ka ta ga": "ka tha ga"})
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཏ་", "ཐ་"), ("ག། །", "ག། །"))

    models = Models(byt5="BDRC/Bo-Spell-Checker", byt5_endorse=True)
    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]), models=models).notes

    [(sources, options)] = calls.translated
    assert sources == [[*"ka ta ga", "</s>"], [*"ka tha ga", "</s>"]]
    assert options["beam_size"] == 3
    assert options["repetition_penalty"] == 1.0
    assert options["max_decoding_length"] == int(10 * 1.6)  # the model card's 1.6 times the source
    assert [(r.text, r.score.endorsements) for r in note.readings] == [("ཏ་", ()), ("ཐ་", ("ཏ་",))]


def test_the_spell_checker_loads_from_a_local_copy_of_the_model_repository_without_downloading(monkeypatch, tmp_path):
    calls = fake_runtime(monkeypatch, tmp_path)
    snapshot = tmp_path / "hub" / "models--BDRC--Bo-Spell-Checker" / "snapshots" / "ccff7f4"
    (snapshot / "ct2-int8").mkdir(parents=True)
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཏ་", "ཐ་"), ("ག།", "ག།"))

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]), models=Models(byt5=snapshot))

    assert calls.downloads == []
    assert calls.translators == [(str(snapshot / "ct2-int8"), "cpu", "int8")]
    assert edition.stamp.models == ("byt5:BDRC/Bo-Spell-Checker@ccff7f4",)


def test_without_ctranslate2_loading_the_spell_checker_says_to_install_the_models_extra(monkeypatch):
    monkeypatch.setitem(sys.modules, "ctranslate2", None)
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཏ་", "ཐ་"), ("ག།", "ག།"))

    with pytest.raises(ImportError, match=r"bocritic\[models\]"):
        propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]), models=Models(byt5="BDRC/Bo-Spell-Checker"))


def test_the_spell_checker_bocritic_was_tested_with_is_pinned_to_a_full_commit_of_its_repository():
    from bocritic import SPELL_CHECKER

    repo, _, revision = SPELL_CHECKER.partition("@")

    assert repo == "BDRC/Bo-Spell-Checker"
    # the model repository's commit on 2026-12-17 (Hugging Face API, "sha")
    assert revision == "ccff7f4c2c008301288f5f881c7740e5e4c56a28"
