import json

from bocritic import Collation, propose_edition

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

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཀ་ཁ ག།"
    [note] = edition.notes
    assert note.tag == "rule/punctuation_or_spacing_only"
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

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཀ་ཁ་ག།"
    [note] = edition.notes
    assert note.tag == "rule/punctuation_or_spacing_only"
    assert readings(note) == [("ཁ་", ("A",), (), True), ("ཁ་\n", ("B", "C"), ("whitespace_linebreak",), False)]


def test_a_shad_for_a_tsheg_in_one_witness_only_is_a_punctuation_difference():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཁ། ", "ཁ། "),
        ("ག།", "ག།", "ག།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཀ་ཁ་ག།"
    [note] = edition.notes
    assert note.tag == "rule/punctuation_or_spacing_only"
    assert readings(note) == [("ཁ་", ("A",), (), True), ("ཁ། ", ("B", "C"), ("tsheg_merge_split",), False)]


def test_a_head_mark_in_one_witness_only_is_a_punctuation_difference():
    matrix, texts = collation(
        ("༄༅། །", "༄། །", "༄༅། །"),
        ("ཀ་ཁ།", "ཀ་ཁ།", "ཀ་ཁ།"),
    )

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"])).notes

    assert note.tag == "rule/punctuation_or_spacing_only"
    assert readings(note) == [("༄༅། །", ("A", "C"), (), True), ("༄། །", ("B",), ("yig_mgo",), False)]


def test_a_verse_line_closed_by_abbreviation_mark_or_by_shad_is_a_punctuation_difference():
    matrix, texts = collation(
        ("ཀ་ཁ", "ཀ་ཁ", "ཀ་ཁ"),
        ("༴ ", "། ", "། "),
        ("ག་ང།", "ག་ང།", "ག་ང།"),
    )

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"])).notes

    assert note.tag == "rule/punctuation_or_spacing_only"
    assert readings(note) == [("༴ ", ("A",), (), True), ("། ", ("B", "C"), ("punctuation",), False)]


def test_a_non_breaking_tsheg_for_a_tsheg_is_a_punctuation_difference():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཁ༌", "ཁ༌"),
        ("ག།", "ག།", "ག།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཀ་ཁ་ག།"
    [note] = edition.notes
    assert note.tag == "rule/punctuation_or_spacing_only"
    assert readings(note) == [("ཁ་", ("A",), (), True), ("ཁ༌", ("B", "C"), ("graphical_unicode",), False)]


def test_a_double_shad_with_and_without_a_space_is_a_formatting_difference():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ། །", "ཁ།།", "ཁ།།"),
        ("ག།", "ག།", "ག།"),
    )

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"])).notes

    assert note.tag == "rule/punctuation_or_spacing_only"
    assert readings(note) == [("ཁ། །", ("A",), (), True), ("ཁ།།", ("B", "C"), ("whitespace_linebreak",), False)]


def test_readings_at_a_weighed_location_list_their_classes_too():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཁ།", "ཅ་"),
        ("ག།", "ག།", "ག།"),
    )

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"])).notes

    assert note.tag.weighed
    assert [(r.text, r.classes) for r in note.readings] == [
        ("ཁ་", ()),
        ("ཁ།", ("tsheg_merge_split",)),
        ("ཅ་", ("unfolded_1to1",)),
    ]


def spans(edition):
    return [edition.text[n.start : n.end] for n in edition.notes]


def test_a_tsheg_is_set_between_nga_and_a_shad_across_locations():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("བྱུང", "བྱུང", "ཕྱུང"),
        ("།", "།", "།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཀ་བྱུང་།"
    assert spans(edition) == ["བྱུང་"]


def test_no_other_tsheg_is_set_before_a_shad():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཡིན་", "ཡིན་", "ཡོན་"),
        ("།", "།", "།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཀ་ཡིན།"
    assert spans(edition) == ["ཡིན"]


def test_a_space_is_set_in_a_double_shad_across_locations():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ།", "ཁ།", "ཅ།"),
        ("།", "།", "།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཀ་ཁ། །"
    assert spans(edition) == ["ཁ། "]


def test_one_tsheg_and_one_shad_form_are_set_and_notes_after_them_still_point_at_their_text():
    matrix, texts = collation(
        ("ཀ༌", "ཀ༌", "ཀ༌"),
        ("ཁ༌", "ཁ་", "ཁ་"),
        ("ག༎", "ག༎", "ག༎"),
        ("ཅ་", "ཆ་", "ཆ་"),
        ("ཇ།", "ཇ།", "ཇ།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཀ་ཁ་ག། །ཆ་ཇ།"
    assert [n.tag for n in edition.notes] == ["rule/punctuation_or_spacing_only", "weighed/clear_winner"]
    assert spans(edition) == ["ཁ་", "ཆ་"]
    assert edition.notes[0].readings[0].text == "ཁ༌"  # the readings stay as the witnesses write them


def test_the_plain_rendering_leaves_typography_notes_out_and_the_json_keeps_them():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཁ་", "ཁ།", "ཁ།"),
        ("ག་", "ག་", "ག་"),
        ("ཅ་", "ཆ་", "ཆ་"),
        ("ཇ།", "ཇ།\n", "ཇ།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.render() == (
        "ཀ་ཁ་ག་ཆ་[1]ཇ།\n"
        "\n"
        "[1] ཆ་] B C; ཅ་ A (weighed/clear_winner, 67%)\n"
        "    ཆ་ support 67 × validity 100 = 67; ཅ་ support 33 × validity 100 = 33\n"
    )
    notes = json.loads(edition.to_json())["notes"]
    assert [n["tag"] for n in notes] == [
        "rule/punctuation_or_spacing_only",
        "weighed/clear_winner",
        "rule/punctuation_or_spacing_only",
    ]
    assert [r["classes"] for r in notes[0]["readings"]] == [[], ["tsheg_merge_split"]]
