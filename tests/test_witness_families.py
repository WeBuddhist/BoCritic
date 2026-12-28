"""Witness families: copies of one exemplar share one vote in support."""

from bocritic import Collation, propose_edition

from .collation import collation

# Two independent manuscripts (M1, the base, and M2) and three copies of one print (P1-P3).
SIGLA = ["M1", "P1", "P2", "P3", "M2"]


def test_three_copies_of_one_print_count_once_against_two_independent_manuscripts():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཅ་", "ཅ་", "ཅ་", "ཁ་"),
        ("ཇ་", "ཉ་", "ཉ་", "ཉ་", "ཉ་"),
        ("ག།", "ག།", "ག།", "ག།", "ག།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, SIGLA))

    assert edition.families == (("M1",), ("P1", "P2", "P3"), ("M2",))
    assert edition.text == "ཀ་ཁ་ཉ་ག།"
    first = edition.notes[0]
    assert [(r.text, round(r.score.support, 2), r.score.families) for r in first.readings] == [
        ("ཁ་", 66.67, (("M1",), ("M2",))),
        ("ཅ་", 33.33, (("P1", "P2", "P3"),)),
    ]


def test_a_family_majority_against_more_witnesses_is_flagged_as_a_support_tie():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཅ་", "ཅ་", "ཅ་", "ཁ་"),
        ("ག།", "ག།", "ག།", "ག།", "ག།"),
    )

    [note] = propose_edition(Collation.from_matrix(matrix, texts, SIGLA)).notes

    assert [(r.text, r.chosen) for r in note.readings] == [("ཁ་", True), ("ཅ་", False)]
    assert note.tag == "weighed/support_disputed"  # it leads in families, not in witnesses
    assert note.review


def test_with_only_two_witnesses_nothing_merges():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ་", "ཁཁཁ་"), ("ག།", "ག།"))

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]))

    assert edition.families == (("A",), ("B",))
    [note] = edition.notes
    assert [r.score.support for r in note.readings] == [50, 50]


def test_with_three_witnesses_two_that_always_agree_still_count_twice():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཅ་", "ཅ་"),
        ("ཇ་", "ཉ་", "ཉ་"),
        ("ག།", "ག།", "ག།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.families == (("A",), ("B",), ("C",))
    assert [round(r.score.support, 2) for r in edition.notes[0].readings] == [33.33, 66.67]


def test_punctuation_and_formatting_differences_do_not_count_against_agreement():
    # P3 shares M2's punctuation and line breaks, but reads with P1 and P2 everywhere else.
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཅ་", "ཅ་", "ཅ་", "ཁ་"),
        ("ཇ་", "ཉ་", "ཉ་", "ཉ་", "ཉ་"),
        ("ཏ་", "ཏ་", "ཏ་", "ཏ།", "ཏ།"),
        ("ཐ་", "ཐ་", "ཐ་", "ཐ།", "ཐ།"),
        ("ད་", "ད་", "ད་", "ད་\n", "ད་\n"),
        ("ག།", "ག།", "ག།", "ག།", "ག།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, SIGLA))

    assert edition.families == (("M1",), ("P1", "P2", "P3"), ("M2",))
