"""Witness check: finding the file that is not the text the others are."""

import json
import random
import re

import pytest

from bocritic import WitnessMatch, check_witnesses

from .demos import DEMOS, load_demo

TILO, ZAB, ZLA = "tilo-naro", "zab-mo-nang-don", "zla-od-gzhon-nu"


def text(key, witness=0):
    return load_demo(key).texts[witness]


def check(**texts):
    return check_witnesses(list(texts.values()), list(texts))


def matches(result):
    return {w.siglum: w.match.value for w in result.witnesses}


def damaged(original, share):
    """``original`` with the last letter of that share of its syllables replaced, as bad OCR would."""
    rng = random.Random(1)
    letters = "ཀཁགངཅཆཇཉཏཐདནཔཕབམཙཚཛཝཞཟའཡརལཤསཧཨ"
    return re.sub(
        r"[\u0f40-\u0fbc]+", lambda m: m[0][:-1] + rng.choice(letters) if rng.random() < share else m[0], original
    )


@pytest.mark.parametrize("key", DEMOS)
def test_the_demos_witnesses_are_the_same_text(key):
    demo = load_demo(key)
    result = check_witnesses(demo.texts, demo.sigla)

    assert result.suspects == ()
    assert result.text_found
    assert {w.match for w in result.witnesses} == {WitnessMatch.SAME_TEXT}
    assert min(w.own for w in result.witnesses) > 0.7


@pytest.mark.parametrize("position", [0, 3])
def test_a_wrong_file_is_found_even_as_the_base_witness(position):
    texts = [text(TILO, w) for w in range(3)]
    texts.insert(position, text(ZAB))
    result = check_witnesses(texts, "ABCD")

    assert result.suspects == ("ABCD"[position],)
    assert result.witnesses[position].own < 0.03


def test_a_wrong_file_is_found_next_to_much_longer_texts():
    result = check(A=text(ZAB, 0) + text(TILO, 0), B=text(ZAB, 1) + text(TILO, 1), C=text(ZLA))

    assert result.suspects == ("C",)


@pytest.mark.parametrize("share", [0.3, 0.5])
def test_a_very_noisy_witness_is_not_a_different_text(share):
    result = check(A=text(TILO, 0), B=text(TILO, 1), noisy=damaged(text(TILO, 2), share))

    assert matches(result)["noisy"] == "same_text"
    assert result.witnesses[2].own < 0.5  # but it shows


def test_a_fragment_and_a_collection_are_told_from_a_different_text():
    part = text(TILO, 2)
    result = check(
        A=text(TILO, 0), B=text(TILO, 1), part=part[: len(part) // 5], more=text(ZAB) + part + text(ZLA), C=part
    )

    assert matches(result) == {
        "A": "same_text",
        "B": "same_text",
        "part": "part_of_text",
        "more": "contains_more",
        "C": "same_text",
    }


def test_a_file_with_the_text_in_it_twice_is_not_a_different_text():
    result = check(A=text(TILO, 0), B=text(TILO, 1), C=text(TILO, 2) * 2)

    assert matches(result)["C"] == "same_text"


def test_two_files_that_do_not_match_leave_it_unclear_which_is_wrong():
    result = check(A=text(TILO), B=text(ZLA))

    assert not result.text_found
    assert matches(result) == {"A": "unclear", "B": "unclear"}
    assert result.groups == (("A",), ("B",))


def test_a_witness_of_a_few_syllables_is_too_short_to_tell():
    result = check(A=text(TILO, 0), B=text(TILO, 1), C="ཀ་ཁ་ག་", D="")

    assert matches(result) == {"A": "same_text", "B": "same_text", "C": "too_short", "D": "too_short"}
    assert result.suspects == ()


def test_the_result_is_plain_json():
    data = json.loads(json.dumps(check(A=text(TILO, 0), B=text(TILO, 1), C=text(ZLA)).to_dict()))

    assert data["suspects"] == ["C"]
    assert data["text_found"] is True
    assert data["groups"] == [["A", "B"], ["C"]]
    assert data["witnesses"][2]["match"] == "different_text"


def test_there_is_a_siglum_for_every_text():
    with pytest.raises(ValueError, match="1 sigla for 2 texts"):
        check_witnesses(["ཀ་", "ཁ་"], ["A"])
