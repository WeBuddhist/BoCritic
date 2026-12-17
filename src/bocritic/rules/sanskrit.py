"""The Sanskrit rule (ticket 08): the Sanskrit reading of the majority, one vote per witness
family. Not written yet: it never applies."""

from __future__ import annotations

from ..result import RuleTried
from .core import Resolved, Situation


def sanskrit_majority(situation: Situation) -> Resolved | RuleTried | None:
    return None
