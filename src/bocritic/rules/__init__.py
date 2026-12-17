"""Rule resolver: settles a variant location by a rule, when one can choose.

Each rule (``core.Rule``) looks at one location and chooses a reading, says why it could not, or
does not apply. The rules are tried in ``RULES`` order; the first that chooses settles the
location, and the others that applied but could not choose are kept for its note when no rule
chooses and the location is weighed. A new rule is a function in a module of its own, added to
``RULES``.
"""

from __future__ import annotations

from .core import Resolved, Rule, Situation
from .orthography import orthography
from .particle import particle
from .sanskrit import sanskrit_majority
from .typography import typography
from ..result import RuleTried

RULES: tuple[Rule, ...] = (typography, orthography, particle, sanskrit_majority)


def resolve(situation: Situation, rules: tuple[Rule, ...] = RULES) -> Resolved | tuple[RuleTried, ...]:
    """The first rule's choice, or every rule that applied and why it could not choose."""
    tried = []
    for rule in rules:
        outcome = rule(situation)
        if isinstance(outcome, Resolved):
            return outcome
        if outcome is not None:
            tried.append(outcome)
    return tuple(tried)


__all__ = ["RULES", "Resolved", "Rule", "Situation", "resolve"]
