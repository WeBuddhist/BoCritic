from pytest import approx

from bocritic import Collation, Models, propose_edition

from .collation import collation
from .model_fakes import raw, syllables


class FakeSpellChecker:
    """A spell checker that knows some syllables: it leaves a text unchanged with log10
    probability 0 per syllable it knows and -1 per syllable it does not, and corrects the texts
    given in ``corrections``. It records every call, in order."""

    model = "BDRC/Bo-Spell-Checker@fake"

    def __init__(self, *known, corrections=None, unreadable=()):
        self.known = set(known)
        self.corrections = corrections or {}
        self.unreadable = set(unreadable)
        self.calls = []

    def score(self, texts):
        self.calls.append(("score", list(texts)))
        return [None if t in self.unreadable else -sum(s not in self.known for s in syllables(t)) for t in texts]

    def correct(self, texts):
        self.calls.append(("correct", list(texts)))
        return [None if t in self.unreadable else self.corrections.get(t, t) for t in texts]


def byt5(note):
    """Each reading's ByT5 fluency, scaled and raw."""
    return [(r.text, r.score.weight("byt5"), raw(r.score, "byt5")) for r in note.readings]


def test_byt5_fluency_is_how_likely_the_spell_checker_leaves_the_segment_unchanged_scaled_so_the_best_gets_100():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁཁཁ་ཁཁཁ་", "ཅ་ཅ་"), ("ག།", "ག།"))

    edition = propose_edition(
        Collation.from_matrix(matrix, texts, ["A", "B"]), models=Models(byt5=FakeSpellChecker("ཀ", "ག", "ཅ"))
    )

    [note] = edition.notes
    assert byt5(note) == [("ཁཁཁ་ཁཁཁ་", approx(1), -2), ("ཅ་ཅ་", 100, 0)]
    assert note.weighing.weighers == ("support", "validity", "byt5")


def test_the_spell_checker_only_scores_unless_endorsements_are_asked_for():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ་", "ཅ་"), ("ག།", "ག།"))
    checker = FakeSpellChecker()

    propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]), models=Models(byt5=checker))

    assert [call[0] for call in checker.calls] == ["score"]


def test_byt5_counts_as_much_as_kenlm_so_when_they_disagree_equally_the_scores_tie():
    from .test_kenlm_weighing import FakeLM

    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ་", "ཅ་"), ("ག།", "ག།"))
    models = Models(kenlm=FakeLM("ཀ", "ག", "ཁ"), byt5=FakeSpellChecker("ཀ", "ག", "ཅ"))

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]), models=models).notes

    assert note.weighing.weighers == ("support", "validity", "kenlm", "byt5")
    assert [r.score.combined for r in note.readings] == [approx(50 * (100 + 100 + 10) / 3 / 100)] * 2
    assert note.tag == "weighed/equal_scores"
    assert [r.chosen for r in note.readings] == [True, False]


def test_without_the_spell_checker_the_result_says_byt5_was_not_used():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ་", "ཅ་"), ("ག།", "ག།"))

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]))

    [note] = edition.notes
    assert "byt5" not in note.weighing.weighers
    assert all(w.weigher != "byt5" for r in note.readings for w in r.score.weights)
    assert not any(m.startswith("byt5:") for m in edition.stamp.models)


def test_the_version_stamp_names_the_spell_checker_and_its_revision():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ་", "ཅ་"), ("ག།", "ག།"))

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]), models=Models(byt5=FakeSpellChecker()))

    assert edition.stamp.models == ("byt5:BDRC/Bo-Spell-Checker@fake",)


def test_byt5_abstains_on_a_reading_with_no_syllable_and_on_a_segment_it_cannot_read():
    matrix, texts = collation(("ཀ་", "ཀ་", "ཀ་", "ཀ་"), ("ཁ་", "ཅ་", "།", None), ("ག།", "ག།", "ག།", "ག།"))
    checker = FakeSpellChecker("ཀ", "ག", unreadable={"ཀ་ཅ་ག།"})

    [note] = propose_edition(
        Collation.from_matrix(matrix, texts, ["A", "B", "C", "D"]), models=Models(byt5=checker)
    ).notes

    assert byt5(note) == [("ཁ་", 100, -1), ("ཅ་", None, None), ("།", None, None), ("", None, None)]
    assert [r.score.abstained for r in note.readings] == [(), ("byt5",), ("validity", "byt5"), ("validity", "byt5")]


def test_segments_are_scored_in_one_batch():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཏ་", "ཐ་"), ("ག། །", "ག། །"), ("ད་", "ན་"), ("ང།", "ང།"))
    checker = FakeSpellChecker()

    propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]), models=Models(byt5=checker))

    assert [call for call in checker.calls if call[0] == "score"] == [
        ("score", ["ཀ་ཏ་ག། །", "ཀ་ཐ་ག། །", "ད་ང།", "ན་ང།"])
    ]


def test_when_the_spell_checker_corrects_one_readings_segment_into_anothers_the_note_records_its_endorsement():
    matrix, texts = collation(("ཀ་", "ཀ་", "ཀ་"), ("ཁ་", "ཅ་", "ཆ་"), ("ག།", "ག།", "ག།"))
    # ཁ is corrected into ཅ, ཆ into a reading no witness has: only ཅ is endorsed
    checker = FakeSpellChecker(corrections={"ཀ་ཁ་ག།": "ཀ་ཅ་ག།", "ཀ་ཆ་ག།": "ཀ་ཇ་ག།"})

    [note] = propose_edition(
        Collation.from_matrix(matrix, texts, ["A", "B", "C"]), models=Models(byt5=checker, byt5_endorse=True)
    ).notes

    assert [(r.text, r.score.endorsements) for r in note.readings] == [("ཁ་", ()), ("ཅ་", ("ཁ་",)), ("ཆ་", ())]


def test_the_spell_checker_corrects_every_segment_of_a_wave_in_one_pass():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཏ་", "ཐ་"), ("ག། །", "ག། །"), ("ད་", "ན་"), ("ང།", "ང།"))
    checker = FakeSpellChecker()

    propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]), models=Models(byt5=checker, byt5_endorse=True))

    assert [call for call in checker.calls if call[0] == "correct"] == [
        ("correct", ["ཀ་ཏ་ག། །", "ཀ་ཐ་ག། །", "ད་ང།", "ན་ང།"])
    ]


def test_the_endorsement_is_in_the_json_and_the_plain_rendering():
    from bocritic import CriticalEdition

    matrix, texts = collation(("ཀ་", "ཀ་", "ཀ་"), ("ཁ་", "ཅ་", "ཅ་"), ("ག།", "ག།", "ག།"))
    checker = FakeSpellChecker(corrections={"ཀ་ཁ་ག།": "ཀ་ཅ་ག།"})

    edition = propose_edition(
        Collation.from_matrix(matrix, texts, ["A", "B", "C"]), models=Models(byt5=checker, byt5_endorse=True)
    )

    assert CriticalEdition.from_json(edition.to_json()) == edition
    assert edition.render() == (
        "ཀ་ཅ་[1]ག།\n"
        "\n"
        "[1] ཅ་] B C; ཁ་ A (weighed/clear_winner, 67%)\n"
        "    ཅ་ support 67 × validity 100 × byt5 100 = 67; ཁ་ support 33 × validity 100 × byt5 100 = 33\n"
        "    byt5 corrects ཁ་ → ཅ་\n"
    )
