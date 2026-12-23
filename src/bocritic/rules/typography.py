"""Punctuation and formatting differences keep the base witness's text (``rule/punctuation_or_spacing_only``); the
typographic conventions are applied to the whole critical text afterwards."""

from __future__ import annotations

from ..result import ResolutionTag
from ..taxonomy import typography_only
from .core import Resolved, Situation


def typography(situation: Situation) -> Resolved | None:
    if typography_only(situation.classes):
        return Resolved(0, ResolutionTag.RULE_PUNCTUATION_OR_SPACING_ONLY)
    return None
