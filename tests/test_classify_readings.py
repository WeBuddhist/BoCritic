"""Classification on its own gives the classes a run gives, on a collation or on any locations and readings."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from bocritic import (
    Collation,
    Difference,
    WordLists,
    classify_collation,
    classify_readings,
    lexicons,
    propose_edition,
    sanskrit_detection,
)

from .collation import collation
from .demos import DEMOS, load_demo


def _classes(differences):
    return [[d.classes for d in ds] for ds in differences]


@pytest.mark.parametrize("key", DEMOS)
def test_the_classes_are_those_of_a_run(key):
    demo = load_demo(key)
    collated = Collation.from_alignment(demo.alignment, demo.texts, demo.sigla)
    differences = classify_collation(collated)
    assert _classes(differences) == [[r.classes for r in n.readings] for n in propose_edition(collated).notes]

    locations = [(x.base_span, [r.text for r in x.readings]) for x in collated.locations]
    alone = classify_readings(demo.texts[0], locations)
    changed = [(a, b) for xs, ys in zip(differences, alone) for a, b in zip(xs, ys) if a != b]
    assert all("compound" in a.classes for a, _ in changed)  # those found across neighbouring locations


def test_boorthos_and_the_sanskrit_classes_count_with_the_words_around():
    text = "ཐམས་ཅད་ནི། སློབ་དཔོན་པད་མ་འབྱུང་གནས།"
    at = text.index("པད་མ་")
    assert classify_readings(text, [((0, 7), ["ཐམས་ཅད་", "ཐཾད་"]), ((at, at + 5), ["པད་མ་", "པདྨ་"])]) == [
        [Difference(), Difference(("abbreviation",), (("abbreviation", "contracted"),))],
        [Difference(), Difference(("stacking", "sanskrit"), (("stacking", "stacked"),))],
    ]
    assert classify_readings(text, [((0, 7), ["ཐཾད་", "ཐམས་ཅད་"])])[0][1].forms == (("abbreviation", "expanded"),)


def test_a_rewritten_base_reading_is_compared_as_given():
    differences = classify_readings("ཀ་ཅིག་", [((2, 6), ["ཞིག་", "ཞིག་", "ཞིག"])])
    assert _classes(differences) == [[(), (), ("tsheg_merge_split",)]]


def test_the_scripts_of_the_witnesses_that_have_a_reading_say_what_looks_alike():
    location = ((0, 7), ["སངས་རྒྱས་", "སངས་དྱས་", "སངས་དྱས"])
    uchen, ume = ["uchen"], ["ume"]
    [[_, first, second]] = classify_readings("སངས་རྒྱས་", [location], scripts=[[uchen, ume, uchen]])
    assert (first.classes, second.classes) == (("visual_ocr_confusion",), ("unfolded_1to1",))
    [[_, first, _]] = classify_readings("སངས་རྒྱས་", [location], scripts=[[ume, uchen, uchen]])
    assert first.classes == ("visual_ocr_confusion",)
    with pytest.raises(ValueError, match="one entry per reading"):
        classify_readings("སངས་རྒྱས་", [location], scripts=[[uchen]])


def test_the_callers_lists_are_known_besides_boorthos():
    lists = WordLists(abbreviations=[("རྣམ་པར་", "རྣཾར་")], compounds=[("ཀ་ཁ་ག་ང", "ཀ་ང")])
    locations = [((0, 0), ["རྣམ་པར་", "རྣཾར་"]), ((0, 0), ["ཀ་ང་", "ཀ་ཁ་ག་ང་"])]
    assert _classes(classify_readings("", locations)) == [[(), ("divergent",)], [(), ("insertion",)]]
    assert classify_readings("", locations, lists=lists) == [
        [Difference(), Difference(("abbreviation",), (("abbreviation", "contracted"),))],
        [Difference(), Difference(("compound",))],
    ]


@pytest.mark.parametrize(
    ("base", "other", "mismatch"),
    [
        ("སྤྲུལ་ཞིང་", "སྤྲུལ་ཅིང་", True),  # ཅིང doesn't go after ལ
        ("འབྲེལ་བས་", "འབྲེལ་པས་", True),
        ("ཆོས་ཀྱི་", "ཆོས་ཀྱིས་", False),  # both agree with ཆོས
        ("བདག་", "བདཀ་", True),  # not a Tibetan syllable
        ("བྱེད་", "བྱས་", False),
    ],
)
def test_a_form_only_one_reading_has_right_is_flagged(base, other, mismatch):
    [[_, difference]] = classify_readings("", [((0, 0), [base, other])])
    assert difference.validity_mismatch is mismatch


def test_a_compound_is_found_across_neighbouring_locations():
    matrix, texts = collation(
        ("བླ་མའི་རྣམ་", "བླ་མའི་རྣམ་"),
        (None, "པར་"),
        ("ཐར་", "ཐར་"),
        (None, "པ་"),
        ("བཞུགས།", "བཞུགས།"),
    )
    rows = [[cell and tuple(cell[:2]) for cell in row] for row in matrix]
    collated = Collation.from_alignment(rows, texts, ["A", "B"])
    assert [r.text for x in collated.locations for r in x.readings] == ["", "པར་", "", "པ་"]
    assert _classes(classify_collation(collated)) == [[(), ("compound",)], [(), ("compound",)]]


def test_a_collation_has_one_known_script_per_witness():
    rows, texts = [[(0, 2), (0, 2)]], ["ཀ་", "ཁ་"]
    assert Collation.from_alignment(rows, texts, ["A", "B"]).scripts == ("uchen", "uchen")
    with pytest.raises(ValueError, match="1 scripts for 2 witnesses"):
        Collation.from_alignment(rows, texts, ["A", "B"], ["ume"])
    with pytest.raises(ValueError, match="unknown script 'latin'"):
        Collation.from_alignment(rows, texts, ["A", "B"], ["ume", "latin"])


def test_no_locations_have_no_classes():
    assert classify_readings("ཀ་", []) == []


@pytest.mark.parametrize("location", [((0, 9), ["ཀ་"]), ((-1, 1), ["ཀ་"]), ((0, 1), [])])
def test_a_location_that_cannot_be_right_is_refused(location):
    with pytest.raises(ValueError, match="location"):
        classify_readings("ཀ་", [location])


def test_threads_can_classify_at_once():
    words = ["པདྨ་", "ཨིནྡྲ་", "ཐཾད་", "ཤཱནྟིར་", "བྱེད་", "རྫུས་"]
    texts = [f"ཀུན་{a}{b}ལ་" for a in words for b in words]

    def one(text):
        return classify_readings(text, [((4, len(text) - 2), [text[4:-2], "པད་མ་"])])

    expected = [one(text) for text in texts]
    for cached in (sanskrit_detection._words, lexicons._words_alone):
        cached.cache_clear()
    with ThreadPoolExecutor(8) as pool:
        assert list(pool.map(one, texts)) == expected
