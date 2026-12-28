"""Classification on its own gives the classes a run gives, on any locations and readings."""

import pytest

from bocritic import Collation, classify_readings, propose_edition
from bocritic.reader import read_locations

from .demos import DEMOS, load_demo


@pytest.mark.parametrize("key", DEMOS)
def test_the_classes_are_those_of_a_run(key):
    demo = load_demo(key)
    locations = read_locations(demo.matrix, demo.texts)
    edition = propose_edition(Collation.from_matrix(demo.matrix, demo.texts, demo.sigla))
    classes = classify_readings(demo.texts[0], [(x.base_span, [r.text for r in x.readings]) for x in locations])
    assert classes == [[r.classes for r in note.readings] for note in edition.notes]


def test_boorthos_and_the_sanskrit_classes_count_with_the_words_around():
    text = "ཐམས་ཅད་ནི། སློབ་དཔོན་པད་མ་འབྱུང་གནས།"
    at = text.index("པད་མ་")
    assert classify_readings(text, [((0, 7), ["ཐམས་ཅད་", "ཐཾད་"]), ((at, at + 5), ["པད་མ་", "པདྨ་"])]) == [
        [(), ("abbreviation",)],
        [(), ("stacking", "sanskrit")],
    ]


def test_a_rewritten_base_reading_is_compared_as_given():
    assert classify_readings("ཀ་ཅིག་", [((2, 6), ["ཞིག་", "ཞིག་", "ཞིག"])]) == [[(), (), ("tsheg_merge_split",)]]


def test_no_locations_have_no_classes():
    assert classify_readings("ཀ་", []) == []


@pytest.mark.parametrize("location", [((0, 9), ["ཀ་"]), ((-1, 1), ["ཀ་"]), ((0, 1), [])])
def test_a_location_that_cannot_be_right_is_refused(location):
    with pytest.raises(ValueError, match="location"):
        classify_readings("ཀ་", [location])
