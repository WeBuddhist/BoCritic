"""The benchmark's volume: a demo collation repeated, which BoCritic reads as the demo once per copy."""

import json

from bocritic import Collation, propose_edition

from .demos import DEMOS_DIR, load_demo, summarize
from .volume import volume


def test_a_volume_of_a_demo_has_each_witness_repeated_to_the_size_asked_for():
    demo = load_demo("zla-od-gzhon-nu")

    big = volume(demo, characters=2 * len(demo.texts[0]) + 1)

    assert big.sigla == demo.sigla
    assert big.texts == [text * 3 for text in demo.texts]
    assert len(big.matrix) == 3 * len(demo.matrix)


def test_a_volume_of_a_demo_gets_the_demos_golden_summary_once_per_copy():
    demo = load_demo("zla-od-gzhon-nu")
    golden = json.loads((DEMOS_DIR / demo.key / "summary.json").read_text(encoding="utf-8"))

    big = volume(demo, characters=2 * len(demo.texts[0]))
    summary = summarize(propose_edition(Collation.from_matrix(big.matrix, big.texts, big.sigla)))

    assert summary == {
        "families": golden["families"],
        "locations": 2 * golden["locations"],
        "by_tag": {tag: 2 * n for tag, n in golden["by_tag"].items()},
        "by_class": {cls: 2 * n for cls, n in golden["by_class"].items()},
    }
