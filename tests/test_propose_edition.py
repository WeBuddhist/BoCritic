import pytest

from bocritic import propose_edition

from .collation import collation


def test_a_differing_row_becomes_a_variant_location_with_a_note():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཅ་", "ཁ་"),
        ("ག།", "ག།", "ག།"),
    )

    edition = propose_edition(matrix, texts, ["A", "B", "C"])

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

    edition = propose_edition(matrix, texts, ["A", "B", "C"])

    assert edition.text == "ཀ་ཅ་ག་ཉ་ང།"
    assert [(n.start, n.end) for n in edition.notes] == [(2, 4), (6, 8)]
    assert [edition.text[n.start : n.end] for n in edition.notes] == ["ཅ་", "ཉ་"]


def test_an_omission_is_a_reading_of_its_own_and_can_be_proposed():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", None, None),
        ("ག།", "ག།", "ག།"),
    )

    edition = propose_edition(matrix, texts, ["A", "B", "C"])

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

    edition = propose_edition(matrix, texts, ["A", "B", "C"])

    assert edition.text == "ཀ་ཁ་ག།"
    [note] = edition.notes
    assert (note.start, note.end) == (2, 4)


def test_rows_of_different_widths_are_rejected():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ།", "ཁ།"))
    matrix[1] = matrix[1][:1]

    with pytest.raises(ValueError, match="row 1 has 1 cells, row 0 has 2"):
        propose_edition(matrix, texts, ["A", "B"])


def test_a_sigla_count_that_does_not_match_the_columns_is_rejected():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ།", "ཅ།"))

    with pytest.raises(ValueError, match="3 sigla for 2 witness columns"):
        propose_edition(matrix, texts, ["A", "B", "C"])


def test_a_text_count_that_does_not_match_the_columns_is_rejected():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ།", "ཅ།"))

    with pytest.raises(ValueError, match="1 texts for 2 witness columns"):
        propose_edition(matrix, texts[:1], ["A", "B"])


@pytest.mark.parametrize("cell", [(2, 9, 1, "ཁ།"), (-1, 2, 1, "ཀ་"), (3, 2, 1, "")])
def test_a_cell_outside_its_witness_text_is_rejected(cell):
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ།", "ཅ།"))
    matrix[1][1] = cell

    with pytest.raises(ValueError, match=r"row 1, witness B: cell .* outside its text \(4 characters\)"):
        propose_edition(matrix, texts, ["A", "B"])


def test_the_matrix_is_read_as_plain_lists_as_after_a_json_round_trip():
    matrix, texts = collation(("ཀ་", "ཀ་", "ཀ་"), ("ཁ།", "ཅ།", "ཅ།"))
    as_lists = [[list(cell) for cell in row] for row in matrix]
    frozen = [[list(cell) for cell in row] for row in matrix]

    edition = propose_edition(as_lists, texts, ["A", "B", "C"])

    assert edition.text == "ཀ་ཅ།"
    assert as_lists == frozen
