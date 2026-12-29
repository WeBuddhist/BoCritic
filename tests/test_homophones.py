"""Readings that sound the same: KenLM ranks them, and the witnesses count where it hesitates (ADR 0013)."""

import pytest

from bocritic import KENLM_RANKS, Collation, Models, Policy, Weights, propose_edition
from bocritic.result import ResolutionTag
from bocritic.taxonomy import homophones_only

from .collation import collation
from .test_byt5_weighing import FakeSpellChecker
from .test_kenlm_weighing import FakeLM

SAME = ("བསྟན་", "བརྟན་", "བསྟན་", "བསྟན་")  # both are read tän
OTHER = ("ཁ་", "མ་", "ཁ་", "ཁ་")
LM = Models(kenlm=FakeLM("ཀ", "ང", "བརྟན", "མ"))  # prefers B's reading at both


def note(row, models=LM, policy=Policy()):
    matrix, texts = collation(["ཀ་"] * len(row), row, ["ང།"] * len(row))
    [found] = propose_edition(Collation.from_matrix(matrix, texts, list("ABCD")[: len(row)]), models, policy).notes
    return found


def chosen(found):
    return next(r.text for r in found.readings if r.chosen)


def test_kenlm_wins_over_the_majority_between_homophones_and_the_proposal_is_flagged():
    found = note(SAME)

    assert chosen(found) == "བརྟན་"
    assert found.weighing.combination == "support^0.5 × mean(kenlm)"
    assert found.tag is ResolutionTag.WEIGHED_SUPPORT_DISPUTED and found.review


def test_other_readings_are_weighed_as_before():
    found = note(OTHER)

    assert chosen(found) == "ཁ་"
    assert found.weighing.combination == "support × mean(validity, kenlm)"


def test_the_majority_decides_between_homophones_when_kenlm_does_not():
    found = note(SAME, Models(kenlm=FakeLM("ཀ", "ང")))

    assert chosen(found) == "བསྟན་"
    assert found.weighing.combination == "support^0.5 × mean(kenlm)"


@pytest.mark.parametrize("models", [None, Models(byt5=FakeSpellChecker("ཀ", "ང", "བརྟན"))])
def test_without_kenlm_homophones_are_weighed_like_the_rest(models):
    found = note(SAME, models)

    assert chosen(found) == "བསྟན་"
    assert found.weighing.combination.startswith("support × mean(validity")


def test_the_editor_can_switch_it_off_or_set_other_weights():
    assert chosen(note(SAME, policy=Policy(homophones=None))) == "བསྟན་"
    assert chosen(note(SAME, policy=Policy(homophones=Weights(support=2)))) == "བསྟན་"


@pytest.mark.parametrize(
    "classes, alike",
    [
        ([(), ("homophone_strict",)], True),
        ([(), ("homophone",), ("homophone_strict", "punctuation")], True),
        ([(), ("visual_ocr_confusion", "homophone")], True),
        ([(), ("homophone",), ("unfolded_1to1",)], False),
        ([(), ("homophone", "insertion")], False),
        ([(), ("homophone_strict", "verb_form")], False),
        ([(), ("homophone",), ("homophone", "verb_transitivity")], False),
        ([(), ("case_marker/allomorph",)], False),
        ([(), ("verb_form",)], False),
        ([()], False),
    ],
)
def test_all_the_readings_must_be_homophones_and_nothing_more(classes, alike):
    assert homophones_only(classes) is alike


def test_the_default_is_recorded_in_the_stamp():
    matrix, texts = collation(("ཀ་", "ཁ་"))
    assert propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"])).stamp.policy.homophones == KENLM_RANKS
