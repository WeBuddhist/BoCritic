"""End-to-end checks: the public function on pydurma-ui's three demo collations."""

import ast
import json
import os
import re
import sys
from pathlib import Path

import pytest

import bocritic
from bocritic import Collation, propose_edition
from bocritic.result import ResolutionTag

from .demos import DEMOS, DEMOS_DIR, load_demo, summarize

SRC = Path(bocritic.__file__).parent

# The spec's closed list of resolution tags, written out so that a new tag is a deliberate change.
CLOSED_TAGS = {
    ResolutionTag(tag)
    for tag in (
        "rule/shorthand_written_out",
        "rule/modern_spelling",
        "rule/preferred_spelling",
        "rule/correct_particle",
        "rule/sanskrit_most_votes",
        "rule/punctuation_or_spacing_only",
        "weighed/clear_winner",
        "weighed/support_disputed",
        "weighed/low_confidence",
        "weighed/equal_scores",
    )
}


@pytest.fixture(scope="module", params=DEMOS)
def run(request):
    demo = load_demo(request.param)
    return demo, propose_edition(Collation.from_matrix(demo.matrix, demo.texts, demo.sigla))


def _set_aside_typography(text):
    """The text without what the typographic conventions change: tsheg, spaces and shad forms."""
    return re.sub(r"[\s\u0f0b\u0f0c]", "", text).replace("\u0f0e", "\u0f0d\u0f0d")


def test_the_critical_text_is_the_base_text_with_each_location_replaced_by_its_proposal(run):
    demo, edition = run
    noted = {note.rows[0]: note for note in edition.notes}
    expected, row = [], 0
    while row < len(demo.matrix):
        note = noted.get(row)
        if note is None:
            expected.append(demo.witness_text(0, (row,)))
            row += 1
        else:
            [proposal] = [r.text for r in note.readings if r.chosen]
            expected.append(proposal)
            row = note.rows[-1] + 1

    # The typographic conventions then set tsheg, spaces and shad forms across the whole text.
    assert _set_aside_typography(edition.text) == _set_aside_typography("".join(expected))
    for note in edition.notes:
        [chosen] = [r.text for r in note.readings if r.chosen]
        assert _set_aside_typography(edition.text[note.start : note.end]) == _set_aside_typography(chosen)


def test_every_proposal_is_a_reading_its_witnesses_have(run):
    demo, edition = run
    column = {siglum: i for i, siglum in enumerate(demo.sigla)}
    for note in edition.notes:
        [chosen] = [r for r in note.readings if r.chosen]
        assert chosen.sigla
        for reading in note.readings:
            assert {demo.witness_text(column[s], note.rows) for s in reading.sigla} == {reading.text}


def test_every_variant_location_has_one_note_with_a_tag_from_the_closed_list(run):
    demo, edition = run
    differing = {
        row
        for row in range(len(demo.matrix))
        if len({demo.witness_text(column, (row,)) for column in range(len(demo.sigla))}) > 1
    }
    noted = [row for note in edition.notes for row in note.rows]

    assert len(noted) == len(set(noted))
    assert differing <= set(noted)
    assert all(note.tag in CLOSED_TAGS for note in edition.notes)


def test_the_sigla_of_each_note_add_up_to_all_the_witnesses(run):
    demo, edition = run
    for note in edition.notes:
        assert sorted(s for r in note.readings for s in r.sigla) == sorted(demo.sigla)


def test_neither_bocritic_nor_its_tests_import_pydurma(run):
    sources = [*SRC.rglob("*.py"), *Path(__file__).parent.rglob("*.py")]
    imported = {name.split(".")[0].lower() for source in sources for name in _imports(source)}

    assert "pydurma" not in imported
    assert not any(module.split(".")[0].lower() == "pydurma" for module in sys.modules)


def _imports(source):
    for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.module


def test_the_summary_matches_the_golden_summary(run):
    demo, edition = run
    golden = DEMOS_DIR / demo.key / "summary.json"
    summary = summarize(edition)
    if os.environ.get("BOCRITIC_UPDATE_GOLDEN"):
        golden.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    assert golden.exists(), f"no golden summary for {demo.key}; see tests/data/demos/README.md"
    assert summary == json.loads(golden.read_text(encoding="utf-8"))
