"""End-to-end checks: the public function on pydurma-ui's three demo collations."""

import pytest

from bocritic import propose_edition
from bocritic.result import ResolutionTag

from .demos import DEMOS, load_demo

# The spec's closed list of resolution tags, written out so that a new tag is a deliberate change.
CLOSED_TAGS = {
    ResolutionTag(tag)
    for tag in (
        "rule/abbreviation",
        "rule/archaic",
        "rule/variant_spelling",
        "rule/particle",
        "rule/sanskrit_majority",
        "rule/typography",
        "weighed",
        "weighed/support_tie",
        "weighed/low_confidence",
        "weighed/exact_tie",
    )
}


@pytest.fixture(scope="module", params=DEMOS)
def run(request):
    demo = load_demo(request.param)
    return demo, propose_edition(demo.matrix, demo.texts, demo.sigla)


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

    assert edition.text == "".join(expected)
    assert all(edition.text[n.start : n.end] == next(r.text for r in n.readings if r.chosen) for n in edition.notes)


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
