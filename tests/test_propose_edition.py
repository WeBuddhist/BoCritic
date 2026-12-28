import json
from importlib import metadata

import pytest

from bocritic import Collation, CriticalEdition, propose_edition

from .collation import collation


def test_a_differing_row_becomes_a_variant_location_with_a_note():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཅ་", "ཁ་"),
        ("ག།", "ག།", "ག།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཀ་ཁ་ག།"
    [note] = edition.notes
    assert note.rows == (1,)
    assert [(r.text, r.sigla, r.chosen) for r in note.readings] == [
        ("ཁ་", ("A", "C"), True),
        ("ཅ་", ("B",), False),
    ]


def test_the_critical_text_is_the_base_text_with_every_proposal_applied():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཅ་", "ཅ་"),
        ("ག་", "ག་", "ག་"),
        ("ཇ་", "ཉ་", "ཉ་"),
        ("ང།", "ང།", "ང།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཀ་ཅ་ག་ཉ་ང་།"  # a tsheg between ང and a shad
    assert [(n.start, n.end) for n in edition.notes] == [(2, 4), (6, 8)]
    assert [edition.text[n.start : n.end] for n in edition.notes] == ["ཅ་", "ཉ་"]


def test_an_omission_is_a_reading_of_its_own_and_can_be_proposed():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", None, None),
        ("ག།", "ག།", "ག།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཀ་ག།"
    [note] = edition.notes
    assert [(r.text, r.sigla, r.chosen) for r in note.readings] == [
        ("ཁ་", ("A",), False),
        ("", ("B", "C"), True),
    ]
    assert (note.start, note.end) == (2, 2)


def test_a_reading_missing_from_the_base_is_inserted_where_the_base_has_a_gap():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        (None, "ཁ་", "ཁ་"),
        ("ག།", "ག།", "ག།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཀ་ཁ་ག།"
    [note] = edition.notes
    assert (note.start, note.end) == (2, 4)


def test_rows_of_different_widths_are_rejected():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ།", "ཁ།"))
    matrix[1] = matrix[1][:1]

    with pytest.raises(ValueError, match="row 1 has 1 cells, row 0 has 2"):
        propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]))


def test_a_sigla_count_that_does_not_match_the_columns_is_rejected():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ།", "ཅ།"))

    with pytest.raises(ValueError, match="3 sigla for 2 witness columns"):
        propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))


def test_a_text_count_that_does_not_match_the_columns_is_rejected():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ།", "ཅ།"))

    with pytest.raises(ValueError, match="1 texts for 2 witness columns"):
        propose_edition(Collation.from_matrix(matrix, texts[:1], ["A", "B"]))


@pytest.mark.parametrize("cell", [(2, 9, 1, "ཁ།"), (-1, 2, 1, "ཀ་"), (3, 2, 1, "")])
def test_a_cell_outside_its_witness_text_is_rejected(cell):
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ།", "ཅ།"))
    matrix[1][1] = cell

    with pytest.raises(ValueError, match=r"row 1, witness B: cell .* outside its text \(4 characters\)"):
        propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]))


def test_the_matrix_is_read_as_plain_lists_as_after_a_json_round_trip():
    matrix, texts = collation(("ཀ་", "ཀ་", "ཀ་"), ("ཁ།", "ཅ།", "ཅ།"))
    as_lists = [[list(cell) for cell in row] for row in matrix]
    frozen = [[list(cell) for cell in row] for row in matrix]

    edition = propose_edition(Collation.from_matrix(as_lists, texts, ["A", "B", "C"]))

    assert edition.text == "ཀ་ཅ།"
    assert as_lists == frozen


def breakdown(note):
    """Each reading's text with its support, validity and combined score, rounded."""
    return [
        (
            r.text,
            round(r.score.support, 2),
            r.score.weight("validity"),
            round(r.score.combined, 2),
        )
        for r in note.readings
    ]


def test_support_is_each_readings_share_of_the_witnesses():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཅ་", "ཁ་"),
        ("ག།", "ག།", "ག།"),
    )

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"])).notes

    assert breakdown(note) == [("ཁ་", 66.67, 100, 66.67), ("ཅ་", 33.33, 100, 33.33)]
    assert [r.score.supporters for r in note.readings] == [("A", "C"), ("B",)]


def test_validity_falls_to_70_as_a_readings_syllables_are_invalid_and_abstains_without_syllables():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་ཅ་", "ཁ་ཁཁཁ་", "ཁཁཁ་ཅཅཅ་", None),
        ("ག།", "ག།", "ག།", "ག།"),
    )

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C", "D"])).notes

    assert breakdown(note) == [
        ("ཁ་ཅ་", 25, 100, 25),
        ("ཁ་ཁཁཁ་", 25, 85, 21.25),
        ("ཁཁཁ་ཅཅཅ་", 25, 70, 17.5),
        ("", 25, None, 25),
    ]
    assert [r.score.abstained for r in note.readings] == [(), (), (), ("validity",)]


def test_a_clear_lead_in_support_with_60_percent_of_the_scores_is_weighed():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཅ་", "ཅ་"),
        ("ག།", "ག།", "ག།"),
    )

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"])).notes

    assert note.tag == "weighed/clear_winner"
    assert not note.review
    assert round(note.weighing.confidence, 2) == 66.67
    assert note.weighing.weighers == ("support", "validity")


def test_equal_scores_keep_the_base_reading_and_are_flagged():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ་", "ཅ་"), ("ག།", "ག།"))

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]))

    assert edition.text == "ཀ་ཁ་ག།"
    [note] = edition.notes
    assert [r.chosen for r in note.readings] == [True, False]
    assert note.tag == "weighed/equal_scores"
    assert note.review


def test_a_tie_in_support_is_settled_by_the_other_weighers_and_flagged():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁཁཁ་", "ཅ་"), ("ག།", "ག།"))

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]))

    assert edition.text == "ཀ་ཅ་ག།"
    [note] = edition.notes
    assert note.tag == "weighed/support_disputed"
    assert note.review


def test_a_lead_in_support_with_under_60_percent_of_the_scores_is_low_confidence():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁཁཁ་", "ཁཁཁ་", "ཅ་"),
        ("ག།", "ག།", "ག།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཀ་ཁཁཁ་ག།"
    [note] = edition.notes
    assert round(note.weighing.confidence) == 58  # 66.67 × 70 against 33.33 × 100
    assert note.tag == "weighed/low_confidence"
    assert note.review


def test_the_result_carries_one_version_stamp_and_the_witnesses():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ།", "ཅ།"))

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]))

    assert edition.stamp.bocritic == metadata.version("bocritic")
    assert edition.stamp.boortho.startswith(metadata.version("boortho"))
    assert edition.stamp.taxonomy
    assert edition.stamp.models == ()
    assert edition.sigla == ("A", "B")
    assert edition.base == 0


def test_the_result_serializes_to_json_and_back():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", None, "ཁཁཁ་"),
        ("ག།", "ག།", "ག།"),
    )
    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    encoded = edition.to_json()

    data = json.loads(encoded)
    assert data["text"] == edition.text
    assert data["notes"][0]["tag"] == "weighed/equal_scores"
    assert data["notes"][0]["review"] is True
    assert CriticalEdition.from_json(encoded) == edition


@pytest.mark.parametrize(
    "former, tag",
    [
        ("rule/typography", "rule/punctuation_or_spacing_only"),
        ("rule/abbreviation", "rule/shorthand_written_out"),
        ("rule/archaic", "rule/modern_spelling"),
        ("rule/variant_spelling", "rule/preferred_spelling"),
        ("rule/particle", "rule/correct_particle"),
        ("rule/sanskrit_majority", "rule/sanskrit_most_votes"),
        ("weighed", "weighed/clear_winner"),
        ("weighed/support_tie", "weighed/support_disputed"),
        ("weighed/exact_tie", "weighed/equal_scores"),
    ],
)
def test_a_result_saved_with_a_former_tag_name_still_loads(former, tag):
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ་", "ཅ་"))
    data = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"])).to_dict()
    data["notes"][0]["tag"] = former

    [note] = CriticalEdition.from_dict(data).notes

    assert note.tag == tag


def test_an_unknown_tag_is_refused():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ་", "ཅ་"))
    data = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"])).to_dict()
    data["notes"][0]["tag"] = "rule/unknown"

    with pytest.raises(ValueError):
        CriticalEdition.from_dict(data)


def test_the_plain_rendering_gives_the_text_with_numbered_markers_then_the_notes():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཅ་", "ཅ་"),
        ("ག་", "ག་", "ག་"),
        ("ཇ་", None, "ཇ་"),
        ("ང།", "ང།", "ང།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.render() == (
        "ཀ་ཅ་[1]ག་ཇ་[2]ང་།\n"
        "\n"
        "[1] ཅ་] B C; ཁ་ A (weighed/clear_winner, 67%)\n"
        "    ཅ་ support 67 × validity 100 = 67; ཁ་ support 33 × validity 100 = 33\n"
        "[2] ཇ་] A C; om. B (weighed/clear_winner, 67%)\n"
        "    ཇ་ support 67 × validity 100 = 67; om. support 33 × validity – = 33\n"
    )


def test_the_plain_rendering_marks_notes_for_review():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ་", "ཅ་"), ("ག།", "ག།"))

    rendered = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"])).render()

    assert "[1] ཁ་] A; ཅ་ B (weighed/equal_scores, 50%, review)\n" in rendered


def test_readings_are_cut_from_the_original_texts_not_the_normalized_strings():
    texts = ["ཀ་ཁ། །", "ཀ་ཁ།།", "ཀ་ཁ། །"]
    matrix = [
        [(0, 2, 1, "ཀ་"), (0, 2, 1, "ཀ་"), (0, 2, 1, "ཀ་")],
        [(2, 6, 1, "ཁ།"), (2, 5, 1, "ཁ།"), (2, 6, 1, "ཁ།")],
        [(6, 6, 1, "x"), (5, 5, 1, "y"), (6, 6, 1, "z")],
    ]

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"])).notes

    assert note.rows == (1,)
    assert [(r.text, r.sigla) for r in note.readings] == [("ཁ། །", ("A", "C")), ("ཁ།།", ("B",))]


def test_a_gap_and_an_empty_cell_are_the_same_omission():
    matrix, texts = collation(("ཀ་", "ཀ་", "ཀ་"), ("ཁ།", None, ""))

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"])).notes

    assert [(r.text, r.sigla) for r in note.readings] == [("ཁ།", ("A",)), ("", ("B", "C"))]
