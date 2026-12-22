"""The real spell checker on a short segment. Skipped unless CTranslate2, pyewts and
huggingface_hub are installed, a Hugging Face token is available and the model is already in the
local Hugging Face cache: this test never downloads it."""

from pathlib import Path

import pytest

from bocritic import SPELL_CHECKER, Models, propose_edition

from .collation import collation

ctranslate2 = pytest.importorskip("ctranslate2")
pytest.importorskip("pyewts")
huggingface_hub = pytest.importorskip("huggingface_hub")


@pytest.fixture(scope="module")
def snapshot():
    if not huggingface_hub.get_token():
        pytest.skip("no Hugging Face token")
    repo, _, revision = SPELL_CHECKER.partition("@")
    try:
        path = huggingface_hub.snapshot_download(
            repo, revision=revision, allow_patterns=["ct2-int8/*"], local_files_only=True
        )
    except Exception:
        pytest.skip(f"{SPELL_CHECKER} is not in the local Hugging Face cache")
    return Path(path)


def test_ctranslate2_scores_the_end_of_the_identity_target_itself(snapshot):
    # checks the choice in byt5_scorer._identity: the target goes without </s>, which is scored
    translator = ctranslate2.Translator(str(snapshot / "ct2-int8"), device="cpu", compute_type="int8")
    source = [*"ji bzhin yid kyis", "</s>"]

    [result] = translator.score_batch([source], [source[:-1]])

    assert result.tokens == source
    assert len(result.log_probs) == len(source)


def test_the_real_spell_checker_prefers_and_endorses_the_model_cards_correction(snapshot):
    matrix, texts = collation(
        ("ཇི་བཞིན་", "ཇི་བཞིན་"), ("ཡིང་", "ཡིད་"), ("ཀྱིས་སྤྲུལ་པ་འཕུལ་བ་ཡིས།", "ཀྱིས་སྤྲུལ་པ་འཕུལ་བ་ཡིས།")
    )

    models = Models(byt5=snapshot, byt5_endorse=True)
    edition = propose_edition(matrix, texts, ["A", "B"], models=models)

    assert edition.stamp.models == (f"byt5:{SPELL_CHECKER}",)
    [note] = edition.notes
    assert [(r.text, r.score.weight("byt5")) for r in note.readings][1] == ("ཡིད་", 100)
    assert note.readings[0].score.weight("byt5") < 100
    assert note.readings[1].score.endorsements == ("ཡིང་",)
    assert edition.text == "ཇི་བཞིན་ཡིད་ཀྱིས་སྤྲུལ་པ་འཕུལ་བ་ཡིས།"
