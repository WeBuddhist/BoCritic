"""BoOrtho's orthography rules: abbreviation, archaic form and variant spelling (ADRs 0002, 0004, 0006)."""

import ast
from pathlib import Path

import boortho

import bocritic
from bocritic import Collation, CriticalEdition, propose_edition
from bocritic.result import RuleTried, RuleUse

from .collation import collation


def classes(note):
    return [(r.text, r.classes) for r in note.readings]


def test_a_variant_spelling_from_boortho_is_its_own_class_and_not_a_homophone():
    matrix, texts = collation(("ཀ་", "ཀ་"), ("བེད་", "པེད་"), ("ཡིན།", "ཡིན།"))

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"])).notes

    assert classes(note) == [("བེད་", ()), ("པེད་", ("variant_spelling",))]


def test_an_archaic_form_from_boortho_is_its_own_class():
    matrix, texts = collation(("ཁ་", "ཁ་"), ("མེད་", "མྱེད་"), ("པ་ཡིན།", "པ་ཡིན།"))

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"])).notes

    assert classes(note) == [("མེད་", ()), ("མྱེད་", ("archaic",))]


def test_the_modern_form_in_one_witness_beats_the_archaic_form_in_five():
    sigla = ["A", "B", "C", "D", "E", "F"]
    matrix, texts = collation(("ཁ་",) * 6, ("མྱེད་",) * 5 + ("མེད་",), ("པ་ཡིན།",) * 6)

    edition = propose_edition(Collation.from_matrix(matrix, texts, sigla))

    assert edition.text == "ཁ་མེད་པ་ཡིན།"
    [note] = edition.notes
    assert note.tag == "rule/modern_spelling"
    assert not note.review
    assert [(r.text, r.sigla, r.chosen) for r in note.readings] == [
        ("མྱེད་", ("A", "B", "C", "D", "E"), False),
        ("མེད་", ("F",), True),
    ]
    # three witness families: F alone, the five copies in two
    assert [round(r.support, 2) for r in note.readings] == [66.67, 33.33]
    assert note.rules_used == (RuleUse("archaic", "boortho/lexicons/archaic.tsv:6", "ཁ་མྱེད", "ཁ་མེད"),)
    assert note.weighing is None and note.rules_tried == ()


def test_the_written_out_form_is_chosen_over_an_abbreviation_inside_a_longer_reading():
    matrix, texts = collation(
        ("ཆོས་",) * 3,
        ("ཐཾད་ནི་",) * 2 + ("ཐམས་ཅད་ནི་",),
        ("བདེན།",) * 3,
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཆོས་ཐམས་ཅད་ནི་བདེན།"
    [note] = edition.notes
    assert note.tag == "rule/shorthand_written_out"
    assert classes(note) == [("ཐཾད་ནི་", ()), ("ཐམས་ཅད་ནི་", ("abbreviation",))]
    assert note.rules_used == (RuleUse("abbreviation", "boortho/lexicons/abbreviation.tsv:91", "ཐཾད", "ཐམས་ཅད"),)


def test_boortho_s_target_spelling_is_chosen_where_the_reading_is_one_syllable_of_the_word():
    matrix, texts = collation(("ཀ་", "ཀ་", "ཀ་"), ("པེད་", "བེད་", "བེད་"), ("ཡིན།", "ཡིན།", "ཡིན།"))

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert edition.text == "ཀ་པེད་ཡིན།"
    [note] = edition.notes
    assert note.tag == "rule/preferred_spelling"
    assert [r.chosen for r in note.readings] == [True, False]
    used = RuleUse("variant_spelling", "boortho/lexicons/variant_spelling.tsv:4", "ཀ་བེད", "ཀ་པེད")
    assert note.rules_used == (used,)


def test_a_location_where_every_reading_is_archaic_is_weighed_and_says_no_witness_has_the_modern_form():
    # སྨིག་མ and སྨྱིག་མ are both archaic forms of སྨྱུག་མ, which no witness has
    matrix, texts = collation(("སྨིག་", "སྨྱིག་", "སྨྱིག་"), ("མ་ཡིན།", "མ་ཡིན།", "མ་ཡིན།"))

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    [note] = edition.notes
    assert note.tag.weighed
    assert edition.text == "སྨྱིག་མ་ཡིན།"
    assert note.rules_tried == (
        RuleTried(
            "archaic",
            "no witness has the modern form",
            ("boortho/lexicons/archaic.tsv:139", "boortho/lexicons/archaic.tsv:149"),
        ),
    )
    assert note.rules_used == ()
    assert "archaic" not in note.readings[1].classes  # BoOrtho maps neither onto the other


def test_an_ambiguous_boortho_entry_does_not_resolve():
    # སྦེ་ཁ is an archaic form of སྦེ་ཀ, or of སྦེ་ག
    matrix, texts = collation(("སྦེ་", "སྦེ་", "སྦེ་"), ("ཁ་", "ཀ་", "ཁ་"), ("ཡིན།", "ཡིན།", "ཡིན།"))

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    [note] = edition.notes
    assert note.tag.weighed
    assert classes(note) == [("ཁ་", ()), ("ཀ་", ("archaic",))]
    assert note.rules_tried == (
        RuleTried("archaic", "BoOrtho's entry is ambiguous", ("boortho/lexicons/archaic.tsv:136",)),
    )


def test_a_variant_spelling_whose_direction_boortho_has_not_decided_does_not_resolve():
    # སག་རྡར -> སེག་རྡར: "direction undecided: form_a -> form_b chosen arbitrarily, needs review"
    matrix, texts = collation(("ཁ་", "ཁ་"), ("སག་", "སེག་"), ("རྡར་ཡིན།", "རྡར་ཡིན།"))

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]))

    [note] = edition.notes
    assert note.tag.weighed
    assert classes(note) == [("སག་", ()), ("སེག་", ("variant_spelling",))]
    assert note.rules_tried == (
        RuleTried(
            "variant_spelling",
            "BoOrtho has not decided the direction of the variant spelling",
            ("boortho/lexicons/variant_spelling.tsv:852",),
        ),
    )


def test_a_location_mixing_an_archaic_difference_with_an_unrelated_one_is_weighed_with_every_class_listed():
    matrix, texts = collation(
        ("ཁ་",) * 3,
        ("མེད་", "མྱེད་", "མེད་ཆེན་"),
        ("པ་ཡིན།",) * 3,
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    [note] = edition.notes
    assert note.tag.weighed
    assert classes(note) == [("མེད་", ()), ("མྱེད་", ("archaic",)), ("མེད་ཆེན་", ("insertion",))]
    assert note.rules_tried == (
        RuleTried("archaic", "a reading differs for another reason", ("boortho/lexicons/archaic.tsv:6",)),
    )


def test_a_reading_with_an_archaic_word_and_an_unrelated_difference_carries_both_classes_and_is_weighed():
    matrix, texts = collation(
        ("ཁ་",) * 2,
        ("མེད་པ་ཡིན", "མྱེད་པ་ཡོད"),
        ("།",) * 2,
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]))

    [note] = edition.notes
    assert note.tag.weighed
    assert classes(note) == [("མེད་པ་ཡིན", ()), ("མྱེད་པ་ཡོད", ("archaic", "unfolded_1to1"))]
    assert [t.reason for t in note.rules_tried] == ["a reading differs for another reason"]


def test_rule_notes_read_back_from_json_and_render_with_the_entry_and_the_support():
    matrix, texts = collation(
        ("ཁ་",) * 3,
        ("མྱེད་", "མྱེད་", "མེད་"),
        ("པ།",) * 3,
        ("སྨིག་", "སྨྱིག་", "སྨྱིག་"),
        ("མ།",) * 3,
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    assert CriticalEdition.from_json(edition.to_json()) == edition
    assert edition.render() == (
        "ཁ་མེད་[1]པ།སྨྱིག་[2]མ།\n"
        "\n"
        "[1] མེད་] C; མྱེད་ A B (rule/modern_spelling)\n"
        "    archaic boortho/lexicons/archaic.tsv:6 ཁ་མྱེད → ཁ་མེད; support མེད་ 33, མྱེད་ 67\n"
        "[2] སྨྱིག་] B C; སྨིག་ A (weighed/clear_winner, 67%)\n"
        "    སྨྱིག་ support 67 × validity 100 = 67; སྨིག་ support 33 × validity 100 = 33\n"
        "    archaic tried: no witness has the modern form"
        " (boortho/lexicons/archaic.tsv:139, boortho/lexicons/archaic.tsv:149)\n"
    )


def test_a_locations_classes_do_not_depend_on_the_other_locations_of_the_run():
    # BoOrtho's single-syllable gate (is རྒྱགས a whole word here?) is decided on the location's
    # own placed reading, whatever else the run has: here an earlier location whose segment
    # also has a single-syllable match (རྒྱགས in རྒྱགས་པའི)
    location = [("། །\n",) * 3, ("རྒྱགས་", "བརྒྱགས་", "བརྒྱགས་"), ("དང་རྒྱགས་པའི་རྒྱུ་མཐུན་དང་། །",) * 3]
    earlier = [("ཀ་",) * 3, ("ཅ་", "ཆ་", "ཅ་"), ("རྒྱགས་པའི་ཆ། །",) * 3]

    def notes(*rows):
        matrix, texts = collation(*rows)
        return [
            (n.tag, classes(n)) for n in propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"])).notes
        ]

    [alone] = notes(*location)
    _, in_the_run = notes(*earlier, *location)

    assert in_the_run == alone


def test_bocritic_uses_only_boorthos_public_functions():
    imported = set()
    for source in Path(bocritic.__file__).parent.rglob("*.py"):
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                assert not any(a.name.startswith("boortho") for a in node.names), source
            elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith("boortho"):
                assert node.module == "boortho", source
                imported |= {alias.name for alias in node.names}

    assert imported and imported <= set(boortho.__all__)
