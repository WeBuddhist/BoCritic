import sys
import types

from pytest import approx

from bocritic import Collation, Models, propose_edition
from bocritic.kenlm_scorer import KenlmScorer

from .collation import collation
from .model_fakes import raw, syllables


class FakeLM:
    """A language model that knows some syllables: log10 0 for each of them, -1 for any other.

    It records every text it is asked to score, in order.
    """

    model = "fake-lm.binary"

    def __init__(self, *known: str) -> None:
        self.known = set(known)
        self.contexts: list[str] = []

    def score(self, texts):
        self.contexts += texts
        return [-sum(s not in self.known for s in syllables(t)) for t in texts]


def kenlm(note):
    """Each reading's KenLM fit, scaled and raw."""
    return [(r.text, r.score.weight("kenlm"), raw(r.score, "kenlm")) for r in note.readings]


def kenlm_of(note):
    return [r.score.weight("kenlm") for r in note.readings]


def test_kenlm_fit_is_what_a_reading_adds_to_its_context_per_syllable_scaled_so_the_best_gets_100():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁཁཁ་ཁཁཁ་", "ཅ་ཅ་"), ("ག།", "ག།"))

    edition = propose_edition(
        Collation.from_matrix(matrix, texts, ["A", "B"]), models=Models(kenlm=FakeLM("ཀ", "ག", "ཅ"))
    )

    [note] = edition.notes
    assert kenlm(note) == [("ཁཁཁ་ཁཁཁ་", approx(10), -1), ("ཅ་ཅ་", 100, 0)]
    assert note.weighing.weighers == ("support", "validity", "kenlm")


def test_without_a_model_weighing_runs_on_support_and_validity_and_the_result_says_kenlm_was_not_used():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁཁཁ་", "ཅ་"), ("ག།", "ག།"))

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]))

    [note] = edition.notes
    assert note.weighing.weighers == ("support", "validity")
    assert all(w.weigher != "kenlm" for r in note.readings for w in r.score.weights)
    assert edition.stamp.models == ()
    assert edition.text == "ཀ་ཅ་ག།"


def test_kenlm_abstains_on_a_reading_with_no_syllable():
    matrix, texts = collation(("ཀ་", "ཀ་", "ཀ་"), ("ཁ་", "།", None), ("ག།", "ག།", "ག།"))

    [note] = propose_edition(
        Collation.from_matrix(matrix, texts, ["A", "B", "C"]), models=Models(kenlm=FakeLM("ཀ", "ག"))
    ).notes

    assert kenlm(note) == [("ཁ་", 100, -1), ("།", None, None), ("", None, None)]
    assert [r.score.abstained for r in note.readings] == [(), ("validity", "kenlm"), ("validity", "kenlm")]


def test_the_version_stamp_names_the_kenlm_model_used():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ་", "ཅ་"), ("ག།", "ག།"))

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]), models=Models(kenlm=FakeLM()))

    assert edition.stamp.models == ("kenlm:fake-lm.binary",)


def test_kenlm_loads_a_binary_model_from_a_path_memory_mapped(monkeypatch, tmp_path):
    loaded = []

    class Model:
        def __init__(self, path, config):
            loaded.append((path, config.load_method))

        def score(self, sentence, bos, eos):
            return -float(len(sentence.split()))

    kenlm = types.SimpleNamespace(
        Model=Model, Config=types.SimpleNamespace, LoadMethod=types.SimpleNamespace(LAZY="lazy")
    )
    monkeypatch.setitem(sys.modules, "kenlm", kenlm)
    path = tmp_path / "BoKenlm-syl-wholeskt.q8.binary"
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ་", "ཅ་ཅ་"), ("ག།", "ག།"))

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]), models=Models(kenlm=str(path)))

    assert loaded == [(str(path), "lazy")]
    assert edition.stamp.models == ("kenlm:BoKenlm-syl-wholeskt.q8.binary",)
    [note] = edition.notes
    assert kenlm_of(note) == [100, 100]  # one syllable more costs every reading 1 per syllable


def test_weighed_locations_in_a_segment_are_judged_left_to_right_each_next_to_the_proposals_before_it():
    matrix, texts = collation(
        ("ཀ་", "ཀ་"),
        ("ཏ་", "ཐ་"),
        ("ག་", "ག་"),
        ("ད་", "ན་"),
        ("ང་", "ང་"),
        ("པ་", "ཕ་"),
        ("ཉ།", "ཉ།"),
    )
    lm = FakeLM("ཀ", "ག", "ང", "ཉ", "ཐ", "ན", "ཕ")

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]), models=Models(kenlm=lm))

    assert edition.text == "ཀ་ཐ་ག་ན་ང་ཕ་ཉ།"
    # each reading in its context, then the context without it; the right context stops at
    # the next weighed location, the left one has the proposals already made
    assert lm.contexts == [
        "ཀ་ཏ་ག་",
        "ཀ་ཐ་ག་",
        "ཀ་ག་",
        "ཀ་ཐ་ག་ད་ང་",
        "ཀ་ཐ་ག་ན་ང་",
        "ཀ་ཐ་ག་ང་",
        "ཀ་ཐ་ག་ན་ང་པ་ཉ།",
        "ཀ་ཐ་ག་ན་ང་ཕ་ཉ།",
        "ཀ་ཐ་ག་ན་ང་ཉ།",
    ]


def test_rule_resolutions_count_on_both_sides_and_punctuation_differences_keep_the_base_text():
    matrix, texts = collation(
        ("ཀ་", "ཀ་"),
        ("ཏ་", "ཐ་"),
        ("ཁ་", "ཁ་"),
        ("མྱེད་", "མེད་"),  # archaic: the rule proposes མེད་
        ("པ་", "པ་"),
        ("ད་", "ན་"),
        ("ཡིན་", "ཡིན་"),
        ("ག་", "ག།"),  # punctuation: the base's tsheg is kept
        ("ཉ།", "ཉ།"),
    )
    lm = FakeLM("ཐ", "ན")

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]), models=Models(kenlm=lm))

    assert [n.tag for n in edition.notes] == [
        "weighed/support_disputed",
        "rule/modern_spelling",
        "weighed/support_disputed",
        "rule/punctuation_or_spacing_only",
    ]
    assert lm.contexts == [
        "ཀ་ཏ་ཁ་མེད་པ་",
        "ཀ་ཐ་ཁ་མེད་པ་",
        "ཀ་ཁ་མེད་པ་",
        "ཀ་ཐ་ཁ་མེད་པ་ད་ཡིན་ག་ཉ།",
        "ཀ་ཐ་ཁ་མེད་པ་ན་ཡིན་ག་ཉ།",
        "ཀ་ཐ་ཁ་མེད་པ་ཡིན་ག་ཉ།",
    ]


def test_each_segment_is_its_own_context():
    matrix, texts = collation(
        ("ཀ་", "ཀ་"),
        ("ཏ་", "ཐ་"),
        ("ག། །", "ག། །"),
        ("ད་", "ན་"),
        ("ང།", "ང།"),
    )
    lm = FakeLM("ཐ", "ན")

    propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]), models=Models(kenlm=lm))

    assert lm.contexts == ["ཀ་ཏ་ག། །", "ཀ་ཐ་ག། །", "ཀ་ག། །", "ད་ང།", "ན་ང།", "ང།"]


def test_kenlm_loads_a_model_from_hugging_face_and_the_stamp_names_its_commit(monkeypatch):
    asked = []
    kenlm = types.SimpleNamespace(
        Model=lambda path, config: path, Config=types.SimpleNamespace, LoadMethod=types.SimpleNamespace(LAZY="lazy")
    )

    def download(repo, file, revision):
        asked.append((repo, file, revision))
        return f"/cache/snapshots/abc123/{file}"

    monkeypatch.setitem(sys.modules, "kenlm", kenlm)
    monkeypatch.setitem(sys.modules, "huggingface_hub", types.SimpleNamespace(hf_hub_download=download))

    scorer = KenlmScorer.load("BDRC/Some-Model@v1")

    assert asked == [("BDRC/Some-Model", "model.binary", "v1")]
    assert scorer.model == "BDRC/Some-Model@abc123"
