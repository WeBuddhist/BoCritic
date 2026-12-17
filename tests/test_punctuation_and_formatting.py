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


def test_a_line_break_in_one_witness_only_is_a_formatting_difference_and_keeps_the_base_text():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཁ་\n", "ཁ་\n"),
        ("ག།", "ག།", "ག།"),
    )

    edition = propose_edition(matrix, texts, ["A", "B", "C"])

    assert edition.text == "ཀ་ཁ་ག།"
    [note] = edition.notes
    assert note.tag == "rule/typography"
    assert readings(note) == [("ཁ་", ("A",), (), True), ("ཁ་\n", ("B", "C"), ("whitespace_linebreak",), False)]


def test_a_shad_for_a_tsheg_in_one_witness_only_is_a_punctuation_difference():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཁ། ", "ཁ། "),
        ("ག།", "ག།", "ག།"),
    )

    edition = propose_edition(matrix, texts, ["A", "B", "C"])

    assert edition.text == "ཀ་ཁ་ག།"
    [note] = edition.notes
    assert note.tag == "rule/typography"
    assert readings(note) == [("ཁ་", ("A",), (), True), ("ཁ། ", ("B", "C"), ("tsheg_merge_split",), False)]


def test_a_head_mark_in_one_witness_only_is_a_punctuation_difference():
    matrix, texts = collation(
        ("༄༅། །", "༄། །", "༄༅། །"),
        ("ཀ་ཁ།", "ཀ་ཁ།", "ཀ་ཁ།"),
    )

    [note] = propose_edition(matrix, texts, ["A", "B", "C"]).notes

    assert note.tag == "rule/typography"
    assert readings(note) == [("༄༅། །", ("A", "C"), (), True), ("༄། །", ("B",), ("yig_mgo",), False)]


def test_a_verse_line_closed_by_abbreviation_mark_or_by_shad_is_a_punctuation_difference():
    matrix, texts = collation(
        ("ཀ་ཁ", "ཀ་ཁ", "ཀ་ཁ"),
        ("༴ ", "། ", "། "),
        ("ག་ང།", "ག་ང།", "ག་ང།"),
    )

    [note] = propose_edition(matrix, texts, ["A", "B", "C"]).notes

    assert note.tag == "rule/typography"
    assert readings(note) == [("༴ ", ("A",), (), True), ("། ", ("B", "C"), ("punctuation",), False)]


def test_a_non_breaking_tsheg_for_a_tsheg_is_a_punctuation_difference():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཁ༌", "ཁ༌"),
        ("ག།", "ག།", "ག།"),
    )

    edition = propose_edition(matrix, texts, ["A", "B", "C"])

    assert edition.text == "ཀ་ཁ་ག།"
    [note] = edition.notes
    assert note.tag == "rule/typography"
    assert readings(note) == [("ཁ་", ("A",), (), True), ("ཁ༌", ("B", "C"), ("graphical_unicode",), False)]


def test_a_double_shad_with_and_without_a_space_is_a_formatting_difference():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ། །", "ཁ།།", "ཁ།།"),
        ("ག།", "ག།", "ག།"),
    )

    [note] = propose_edition(matrix, texts, ["A", "B", "C"]).notes

    assert note.tag == "rule/typography"
    assert readings(note) == [("ཁ། །", ("A",), (), True), ("ཁ།།", ("B", "C"), ("whitespace_linebreak",), False)]


def test_readings_at_a_weighed_location_list_their_classes_too():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཁ།", "ཅ་"),
        ("ག།", "ག།", "ག།"),
    )

    [note] = propose_edition(matrix, texts, ["A", "B", "C"]).notes

    assert note.tag.weighed
    assert [(r.text, r.classes) for r in note.readings] == [("ཁ་", ()), ("ཁ།", ("tsheg_merge_split",)), ("ཅ་", ())]
