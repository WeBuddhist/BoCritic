"""End-to-end checks: the public function on pydurma-ui's three demo collations."""

import pytest

from bocritic import propose_edition

from .demos import DEMOS, load_demo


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
