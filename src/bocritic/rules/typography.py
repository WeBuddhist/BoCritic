"""Punctuation and formatting differences keep the base witness's text (``rule/typography``); the
typographic conventions are applied to the whole critical text afterwards."""

from __future__ import annotations

from ..result import ResolutionTag
from ..taxonomy import typography_only
from .core import Resolved, Situation


def typography(situation: Situation) -> Resolved | None:
    if typography_only(situation.classes):
        return Resolved(0, ResolutionTag.RULE_TYPOGRAPHY)
    return None
