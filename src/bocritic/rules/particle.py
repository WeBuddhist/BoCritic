"""The particle rule (ticket 07): the particle BoOrtho's particle rules accept in context, when
exactly one reading fits. Not written yet: it never applies."""

from __future__ import annotations

from ..result import RuleTried
from .core import Resolved, Situation


def particle(situation: Situation) -> Resolved | RuleTried | None:
    return None
