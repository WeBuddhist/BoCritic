from bocritic import propose_edition

from .collation import collation


def readings(note):
    return [(r.text, r.sigla, r.classes, r.chosen) for r in note.readings]


def test_a_shad_in_one_witness_only_is_a_punctuation_difference_and_keeps_the_base_text():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ", "ཁ", "ཁ"),
        (None, "།", "།"),
        (" ག།", " ག།", " ག།"),
    )

    edition = propose_edition(matrix, texts, ["A", "B", "C"])

    assert edition.text == "ཀ་ཁ ག།"
    [note] = edition.notes
    assert note.tag == "rule/typography"
    assert not note.review
    assert note.weighing is None
    assert readings(note) == [("", ("A",), (), True), ("།", ("B", "C"), ("punctuation",), False)]
    assert (note.start, note.end) == (3, 3)
