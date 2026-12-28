from time import perf_counter

from pytest import approx

from bocritic import Collation, Models, propose_edition
from bocritic.timing import stopwatch

from .collation import collation
from .test_byt5_weighing import FakeSpellChecker
from .test_kenlm_weighing import FakeLM


def _run(models=None):
    matrix, texts = collation(("ཀ་", "ཀ་"), ("ཁ་", "ཅ་"), ("ག", "ག"), ("།", "༎"))
    return propose_edition(Collation.from_matrix(matrix, texts, ["A", "B"]), models=models)


def test_a_run_inside_a_stopwatch_reports_seconds_for_each_stage_of_the_pipeline():
    with stopwatch() as seconds:
        _run()

    assert set(seconds) == {
        "reading",
        "classification",
        "families",
        "rules",
        "weighing",
        "validity",
        "edition",
    }
    assert all(s >= 0 for s in seconds.values())


def test_with_models_their_loading_and_each_models_weighing_are_stages_of_their_own():
    models = Models(kenlm=FakeLM("ཀ", "ག"), byt5=FakeSpellChecker("ཀ", "ག"))

    with stopwatch() as seconds:
        _run(models)

    assert {"models", "kenlm", "byt5"} <= set(seconds)


class SlowLM(FakeLM):
    """A language model that takes a known time to score."""

    def score(self, texts):
        started = perf_counter()
        while perf_counter() - started < 0.05:
            pass
        return super().score(texts)


def test_a_stage_inside_another_counts_only_towards_itself_so_the_stages_add_up_to_the_run():
    started = perf_counter()
    with stopwatch() as seconds:
        _run(Models(kenlm=SlowLM("ཀ", "ག")))
    run = perf_counter() - started

    assert seconds["kenlm"] >= 0.05
    assert seconds["weighing"] < 0.05
    assert sum(seconds.values()) == approx(run, abs=0.01)
