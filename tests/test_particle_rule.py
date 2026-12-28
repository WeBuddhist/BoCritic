"""The particle rule: the particle BoOrtho's particle rules accept in context, when exactly one
reading fits (ADRs 0004, 0006)."""

from bocritic import Collation, propose_edition
from bocritic.result import RuleTried, RuleUse

from .collation import collation


def test_the_genitive_that_fits_the_suffix_before_it_beats_the_wrong_allomorph_in_two_witnesses():
    # ཆོས ends in ས, which takes ཀྱི, not གྱི
    matrix, texts = collation(("ཆོས་",) * 3, ("གྱི་", "གྱི་", "ཀྱི་"), ("རྒྱལ་པོ།",) * 3)

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཆོས་ཀྱི་རྒྱལ་པོ།"
    [note] = edition.notes
    assert note.tag == "rule/correct_particle"
    assert [(r.text, r.classes, r.chosen) for r in note.readings] == [
        ("གྱི་", (), False),
        ("ཀྱི་", ("case_marker/allomorph",), True),
    ]
    assert note.rules_used == (RuleUse("particle", "genitive", "གྱི", "ཀྱི"),)
    assert note.weighing is None and note.rules_tried == ()


def test_a_case_marker_change_where_both_readings_fit_is_weighed_and_says_several_fit():
    # the genitive ཀྱི and the agentive ཀྱིས both follow ས
    matrix, texts = collation(("ཆོས་",) * 3, ("ཀྱི་", "ཀྱིས་", "ཀྱིས་"), ("རྒྱལ་པོ།",) * 3)

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    [note] = edition.notes
    assert note.tag.weighed
    assert [(r.text, r.classes) for r in note.readings] == [("ཀྱི་", ()), ("ཀྱིས་", ("case_marker/change",))]
    assert note.rules_tried == (RuleTried("particle", "several readings fit BoOrtho's particle rules"),)
    assert note.rules_used == ()


def test_where_no_reading_fits_the_particle_boortho_expects_is_not_proposed_and_the_location_is_weighed():
    # after ས BoOrtho expects ཀྱི, which no witness has
    matrix, texts = collation(("ཆོས་",) * 3, ("གྱི་", "གི་", "གི་"), ("རྒྱལ་པོ།",) * 3)

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    [note] = edition.notes
    assert note.tag.weighed
    assert "ཀྱི" not in edition.text
    assert note.rules_tried == (RuleTried("particle", "no reading fits BoOrtho's particle rules", ("genitive",)),)


def test_a_reading_that_fits_is_not_chosen_when_boortho_would_swap_the_other_to_a_particle_no_witness_has():
    # BoOrtho has no rule for ལ, so it fits; it would swap གྱི to ཀྱི, not to ལ
    matrix, texts = collation(("ཆོས་",) * 3, ("གྱི་", "ལ་", "ལ་"), ("རྒྱལ་པོ།",) * 3)

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    [note] = edition.notes
    assert note.tag.weighed
    assert [(r.text, r.classes) for r in note.readings] == [("གྱི་", ()), ("ལ་", ("case_marker/change",))]
    assert note.rules_tried == (RuleTried("particle", "no witness has the particle BoOrtho expects", ("genitive",)),)


def test_a_particle_in_a_location_that_also_differs_in_another_word_is_weighed_and_says_so():
    matrix, texts = collation(("ཆོས་",) * 3, ("གྱི་རྒྱལ་", "གྱི་རྒྱལ་", "ཀྱི་རྒྱས་"), ("པོ།",) * 3)

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    [note] = edition.notes
    assert note.tag.weighed
    assert [(r.text, r.classes) for r in note.readings] == [
        ("གྱི་རྒྱལ་", ()),
        ("ཀྱི་རྒྱས་", ("case_marker/allomorph", "unfolded_1to1")),
    ]
    assert note.rules_tried == (RuleTried("particle", "a reading differs for another reason"),)


def test_the_particle_is_judged_after_the_base_witness_s_word_before_it():
    # གསེར ends in ར, which takes གྱི
    matrix, texts = collation(("གསེར་",) * 3, ("ཀྱི་", "ཀྱི་", "གྱི་"), ("རི་བོ།",) * 3)

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "གསེར་གྱི་རི་བོ།"
    [note] = edition.notes
    assert note.tag == "rule/correct_particle"
    assert note.rules_used == (RuleUse("particle", "genitive", "ཀྱི", "གྱི"),)


def test_every_other_reading_swapped_to_the_one_that_fits_is_named_in_the_note():
    matrix, texts = collation(("ཆོས་",) * 4, ("གི་", "གྱི་", "ཀྱི་", "གི་"), ("རྒྱལ་པོ།",) * 4)

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C", "D"]))

    assert edition.text == "ཆོས་ཀྱི་རྒྱལ་པོ།"
    [note] = edition.notes
    assert note.tag == "rule/correct_particle"
    assert note.rules_used == (
        RuleUse("particle", "genitive", "གི", "ཀྱི"),
        RuleUse("particle", "genitive", "གྱི", "ཀྱི"),
    )
