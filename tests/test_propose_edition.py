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
