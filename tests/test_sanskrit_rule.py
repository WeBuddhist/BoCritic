"""Sanskrit transliteration follows the tradition: the reading of the most witness families."""

from bocritic import Collation, propose_edition
from bocritic.result import RuleTried, RuleUse

from .collation import collation


def classes(note):
    return [(r.text, r.classes) for r in note.readings]


def test_the_sanskrit_reading_of_the_majority_is_chosen_and_classed_as_sanskrit():
    matrix, texts = collation(
        ("སློབ་དཔོན་",) * 3,
        ("པད་མ་", "པདྨ་", "པདྨ་"),
        ("འབྱུང་གནས།",) * 3,
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "སློབ་དཔོན་པདྨ་འབྱུང་གནས།"
    [note] = edition.notes
    assert note.tag == "rule/sanskrit_most_votes"
    assert not note.review
    assert note.difference_class == "sanskrit"
    assert [(r.text, r.chosen) for r in note.readings] == [("པད་མ་", False), ("པདྨ་", True)]
    assert note.rules_used == (RuleUse("sanskrit_majority", "family votes 2 to 1", "པད་མ", "པདྨ"),)
    assert note.weighing is None and note.rules_tried == ()


def test_three_copies_of_one_print_are_one_vote_against_two_independent_manuscripts():
    # M1 (the base) and M2 are independent manuscripts; P1, P2 and P3 are copies of one print.
    sigla = ["M1", "P1", "P2", "P3", "M2"]
    matrix, texts = collation(
        ("ཀ་",) * 5,
        ("ཁ་", "ཅ་", "ཅ་", "ཅ་", "ཁ་"),
        ("ཇ་", "ཉ་", "ཉ་", "ཉ་", "ཉ་"),
        ("སློབ་དཔོན་",) * 5,
        ("པདྨ་", "པད་མ་", "པད་མ་", "པད་མ་", "པདྨ་"),
        ("འབྱུང་གནས།",) * 5,
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, sigla))

    assert edition.families == (("M1",), ("P1", "P2", "P3"), ("M2",))
    note = edition.notes[-1]
    # three witnesses against two, but one family against two: not a support tie
    assert note.tag == "rule/sanskrit_most_votes"
    assert not note.review
    assert [(r.text, r.sigla, round(r.support, 2), r.chosen) for r in note.readings] == [
        ("པདྨ་", ("M1", "M2"), 66.67, True),
        ("པད་མ་", ("P1", "P2", "P3"), 33.33, False),
    ]
    assert note.rules_used == (RuleUse("sanskrit_majority", "family votes 2 to 1", "པད་མ", "པདྨ"),)
    assert edition.text.endswith("སློབ་དཔོན་པདྨ་འབྱུང་གནས།")


def test_a_tie_between_families_is_weighed_and_its_note_says_the_sanskrit_rule_tied():
    # three witnesses split ཤཱནྟི, but they are one family, as M1 and M2 are one each
    sigla = ["M1", "P1", "P2", "P3", "M2"]
    matrix, texts = collation(
        ("ཀ་",) * 5,
        ("ཁ་", "ཅ་", "ཅ་", "ཅ་", "ཁ་"),
        ("ཇ་", "ཉ་", "ཉ་", "ཉ་", "ཉ་"),
        ("སློབ་དཔོན་",) * 5,
        ("ཤཱནྟི་", "ཤཱན་ཏི་", "ཤཱན་ཏི་", "ཤཱན་ཏི་", "ཤནྟི་"),
        ("དེ་ཝས།",) * 5,
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, sigla))

    note = edition.notes[-1]
    assert [(r.text, r.classes) for r in note.readings] == [
        ("ཤཱནྟི་", ()),
        ("ཤཱན་ཏི་", ("stacking", "sanskrit")),  # stacked or split
        ("ཤནྟི་", ("stacking", "sanskrit")),  # a long vowel written short
    ]
    assert note.tag.weighed
    assert note.weighing is not None and note.rules_used == ()
    assert note.rules_tried == (RuleTried("sanskrit_majority", "the Sanskrit readings tie: 1 of 3 family votes each"),)
    assert "sanskrit_majority tried: the Sanskrit readings tie: 1 of 3 family votes each" in edition.render()


def test_a_stacking_difference_botok_does_not_mark_is_settled_by_the_same_rule():
    matrix, texts = collation(
        ("རྡོ་རྗེ་",) * 3,
        ("བཛ་ར་", "བཛྲ་", "བཛྲ་"),
        ("ཡིན།",) * 3,
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    [note] = edition.notes
    assert classes(note) == [("བཛ་ར་", ()), ("བཛྲ་", ("stacking",))]
    assert note.tag == "rule/sanskrit_most_votes"
    assert edition.text == "རྡོ་རྗེ་བཛྲ་ཡིན།"


def test_readings_that_differ_only_in_punctuation_vote_together():
    matrix, texts = collation(
        ("སློབ་དཔོན་",) * 3,
        ("པདྨ་", "པད་མ་", "པདྨ།"),
        ("འབྱུང་གནས།",) * 3,
    )

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"])).notes

    assert note.tag == "rule/sanskrit_most_votes"
    assert [(r.text, r.chosen) for r in note.readings] == [("པདྨ་", True), ("པད་མ་", False), ("པདྨ།", False)]
    assert note.rules_used == (RuleUse("sanskrit_majority", "family votes 2 to 1", "པད་མ", "པདྨ"),)


def test_a_contraction_botok_marks_as_sanskrit_for_its_anusvara_is_not_a_sanskrit_difference():
    matrix, texts = collation(
        ("ཆོས་",) * 3,
        ("ཐཾད་", "ཐཾད་", "ཐམས་ཅད་"),
        ("བདེན།",) * 3,
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    [note] = edition.notes
    assert classes(note) == [("ཐཾད་", ()), ("ཐམས་ཅད་", ("abbreviation",))]
    assert note.tag == "rule/shorthand_written_out"
    assert edition.text == "ཆོས་ཐམས་ཅད་བདེན།"


def test_a_sanskrit_difference_beside_another_difference_is_weighed():
    matrix, texts = collation(
        ("སློབ་དཔོན་",) * 3,
        ("པད་མ་", "པདྨ་", "པདྨ་ཆེན་པོ་"),
        ("འབྱུང་གནས།",) * 3,
    )

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"])).notes

    assert note.tag.weighed
    assert RuleTried("sanskrit_majority", "a reading differs for another reason") in note.rules_tried
