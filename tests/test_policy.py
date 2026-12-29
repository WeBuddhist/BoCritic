"""Policy: how much each weigher counts, and when a proposal is tagged for review."""

import json

import pytest

from bocritic import KENLM_RANKS, Collation, CriticalEdition, Models, Policy, Weights, propose_edition
from bocritic.result import ResolutionTag

from .collation import collation
from .test_byt5_weighing import FakeSpellChecker
from .test_kenlm_weighing import FakeLM

LM = Models(kenlm=FakeLM("ཀ", "མ", "ང"))  # knows B's reading, not the majority's


def note(policy=Policy(), models=LM, row=("ཁ་", "མ་", "ཁ་", "ཁ་")):
    rows = [["ཀ་"] * len(row), row, ["ང།"] * len(row)]
    matrix, texts = collation(*rows)
    edition = propose_edition(Collation.from_matrix(matrix, texts, list("ABCD")[: len(row)]), models, policy)
    [found] = edition.notes
    return found


def chosen(found):
    return next(r.text for r in found.readings if r.chosen)


def test_by_default_a_large_majority_wins_over_the_language_model():
    assert chosen(note()) == "ཁ་"
    assert note().weighing.combination == "support × mean(validity, kenlm)"


def test_with_less_weight_on_support_the_language_model_can_win():
    found = note(Policy(Weights(support=0.25)))

    assert chosen(found) == "མ་"
    assert found.weighing.combination == "support^0.25 × mean(validity, kenlm)"
    assert found.tag is ResolutionTag.WEIGHED_SUPPORT_DISPUTED  # the majority is still against it


def test_without_support_only_the_other_weighers_count_and_support_disputes_nothing():
    found = note(Policy(Weights(support=0)))

    assert chosen(found) == "མ་"
    assert found.weighing.combination == "mean(validity, kenlm)"
    assert found.tag is not ResolutionTag.WEIGHED_SUPPORT_DISPUTED
    assert [round(r.score.support) for r in found.readings] == [67, 33]  # still shown: two of the four are a family


def test_a_weigher_without_weight_is_shown_but_not_counted():
    found = note(Policy(Weights(support=0, validity=1, kenlm=0)), row=("ཁ་", "མ་"))

    assert [r.score.weight("kenlm") for r in found.readings] != [None, None]
    assert [r.score.combined for r in found.readings] == [100, 100]


def test_the_models_can_be_weighed_against_each_other():
    models = Models(kenlm=FakeLM("ཀ", "མ", "ང"), byt5=FakeSpellChecker("ཀ", "ཁ", "ང"))

    assert chosen(note(Policy(Weights(support=0, kenlm=3)), models, ("ཁ་", "མ་"))) == "མ་"
    assert chosen(note(Policy(Weights(support=0, byt5=3)), models, ("ཁ་", "མ་"))) == "ཁ་"


def test_an_omission_does_not_win_because_support_is_left_out():
    found = note(Policy(Weights(support=0)), row=("མ་", None, "མ་", "མ་"))

    assert chosen(found) == "མ་"
    assert found.weighing.combination == "support × mean(validity, kenlm)"


def test_the_confidence_under_which_a_proposal_is_reviewed_is_the_editors():
    sure = note(models=None, row=("ཁ་", "མ་", "ཁ་", "ཁ་"))
    assert round(sure.weighing.confidence) == 67
    assert sure.tag is ResolutionTag.WEIGHED_CLEAR_WINNER

    strict = note(Policy(min_confidence=80), None, ("ཁ་", "མ་", "ཁ་", "ཁ་"))
    assert strict.tag is ResolutionTag.WEIGHED_LOW_CONFIDENCE


def test_the_policy_is_in_the_stamp_and_a_result_saved_without_one_has_the_default():
    matrix, texts = collation(("ཀ་", "ཁ་"))
    policy = Policy(Weights(support=0.5, byt5=2), min_confidence=70)
    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]), policy=policy)
    assert CriticalEdition.from_json(edition.to_json()).stamp.policy == policy

    saved = json.loads(edition.to_json())
    del saved["stamp"]["policy"]
    assert CriticalEdition.from_dict(saved).stamp.policy == Policy(homophones=None)


def test_a_policy_saved_before_homophones_were_ranked_by_kenlm_says_they_were_not():
    matrix, texts = collation(("ཀ་", "ཁ་"))
    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]))
    assert edition.stamp.policy.homophones == KENLM_RANKS

    saved = json.loads(edition.to_json())
    del saved["stamp"]["policy"]["homophones"]
    assert CriticalEdition.from_dict(saved).stamp.policy == Policy(homophones=None)


@pytest.mark.parametrize(
    "weights", [{"support": -1}, {"kenlm": float("nan")}, dict.fromkeys(Weights.__annotations__, 0)]
)
def test_weights_that_cannot_be_right_are_refused(weights):
    with pytest.raises(ValueError, match="weight"):
        Weights(**weights)


def test_a_confidence_that_is_not_a_percentage_is_refused():
    with pytest.raises(ValueError, match="min_confidence"):
        Policy(min_confidence=101)
