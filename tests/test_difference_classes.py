import json
import re
import time
from pathlib import Path

import pytest

from bocritic import Collation, CriticalEdition, classify_collation, propose_edition

from .collation import collation


def test_a_reading_carries_every_class_found_and_the_location_takes_its_most_substantive_reading_class():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("སྦྱོར་", "སྤྱོར་", None),
        ("ག།", "ག།", "ག།"),
    )

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"])).notes

    assert [(r.text, r.classes, r.difference_class) for r in note.readings] == [
        ("སྦྱོར་", (), None),
        ("སྤྱོར་", ("visual_ocr_confusion", "homophone"), "homophone"),
        ("", ("deletion",), "deletion"),
    ]
    assert note.difference_class == "deletion"


def test_the_json_gives_each_reading_and_note_its_most_substantive_class_and_reads_back():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("སྦྱོར་", "སྤྱོར་", "སྤྱོར་"),
        ("ག།", "ག།", "ག།"),
    )

    edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))

    [note] = json.loads(edition.to_json())["notes"]
    assert note["difference_class"] == "homophone"
    assert [r["difference_class"] for r in note["readings"]] == [None, "homophone"]
    assert CriticalEdition.from_json(edition.to_json()) == edition


PAGE = "སངས་རྒྱས་དང་བྱང་ཆུབ་སེམས་དཔའ་ཐམས་ཅད་ལ་ཕྱག་འཚལ་ལོ། " * 200
ANOTHER_PAGE = "ཆོས་ཀྱི་འཁོར་ལོ་རབ་ཏུ་བསྐོར་བའི་མཛད་པ་བཟང་པོ། " * 200


def test_a_long_passage_is_a_deletion_or_divergent_without_letter_analysis_and_quickly():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་", "ཀ་"),
        (PAGE, None, ANOTHER_PAGE, "ཀུན་"),
        ("ག།", "ག།", "ག།", "ག།"),
    )

    started = time.perf_counter()
    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C", "D"])).notes

    # About 0.4 s, and about 3 times that under coverage tracing: the bound catches a stall, not jitter.
    assert time.perf_counter() - started < 5
    assert [r.classes for r in note.readings] == [(), ("deletion",), ("divergent",), ("divergent",)]


def test_a_passage_missing_from_the_base_is_an_insertion():
    nine = "ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ་ཉ་ཏ་"
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        (None, nine, "ཐ་ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ་ཉ་ཏ་"),
        ("ག།", "ག།", "ག།"),
    )

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"])).notes

    assert [r.classes for r in note.readings] == [(), ("insertion",), ("insertion",)]


def test_a_reading_of_several_words_is_compared_letter_by_letter():
    matrix, texts = collation(
        ("ཀ་", "ཀ་", "ཀ་"),
        ("ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ་ཉ་", "ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ་", "ཀ་ཁ་ག་ང་ཅ་ཆ་ཇ་ཉ་ཏ་"),
        ("ག།", "ག།", "ག།"),
    )

    [note] = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"])).notes

    assert [r.classes for r in note.readings] == [(), ("deletion",), ("insertion",)]


EXAMPLES = Path(__file__).parent / "data" / "taxonomy_examples.tsv"


def _unescape(s):
    return re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), s).replace("\\n", "\n")


def _tags(column):
    """The classes and the forms of a column (``abbreviation:contracted``)."""
    tags = [t.partition(":") for t in column.split(",")]
    return tuple(t for t, *_ in tags), {t: form for t, _, form in tags if form}


def _examples():
    params = []
    for n, line in enumerate(EXAMPLES.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip() or line.startswith("#"):
            continue
        base, other, tags, scripts, note, *difference = line.split("\t")
        expected = _tags(difference[0]) if difference else _tags(tags)
        scripts = [s for s in scripts.split(",") if s] or ["uchen"]
        params.append(pytest.param(_unescape(base), _unescape(other), *expected, scripts, id=f"{n}:{note}"))
    return params


@pytest.mark.parametrize(("base", "other", "tags", "forms", "scripts"), _examples())
def test_pydurma_ui_taxonomy_example(base, other, tags, forms, scripts):
    matrix, texts = collation((base or None, other or None))

    collated = Collation.from_matrix(matrix, texts, ["A", "B"], [scripts[0], scripts[-1]])
    [[_, difference]] = classify_collation(collated)

    assert difference.classes == tags
    assert dict(difference.forms).items() >= forms.items()


def test_the_taxonomy_examples_record_a_reason_for_each_difference_from_pydurma_ui():
    for line in EXAMPLES.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            fields = line.split("\t")
            assert len(fields) in (5, 7) and (len(fields) == 5 or fields[6].strip()), line
