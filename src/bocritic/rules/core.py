"""What a rule sees at a variant location, and what it answers."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from ..families import Families
from ..lexicons import Lexicons
from ..reader import VariantLocation
from ..result import ResolutionTag, RuleTried, RuleUse

# Why a rule that applies cannot choose: some reading differs from the others for a reason the
# rule does not cover.
MIXED = "a reading differs for another reason"


@dataclass(frozen=True)
class Situation:
    """One variant location as the rules see it.

    ``classes`` are each reading's classes against the base witness's reading; ``left`` and
    ``right`` the base witness's segment before and after the location (a reading is judged in
    place there); ``lexicons`` BoOrtho's matches on the readings so placed.
    """

    location: VariantLocation
    classes: Sequence[tuple[str, ...]]
    families: Families
    left: str
    right: str
    lexicons: Lexicons

    @property
    def texts(self) -> list[str]:
        return [reading.text for reading in self.location.readings]

    def support(self, index: int) -> float:
        """A reading's support (0-100): its share of the votes, one per witness family."""
        return self.families.support(self.location.readings[index].witnesses)


@dataclass(frozen=True)
class Resolved:
    """A rule's choice: the reading (an index into the location's readings), its tag, and what it
    went by."""

    chosen: int
    tag: ResolutionTag
    used: tuple[RuleUse, ...] = ()


# A rule answers ``Resolved`` when it chooses, ``RuleTried`` when it applies but cannot choose
# (and says why), and ``None`` when it does not apply. It only ever chooses a reading some witness
# has (ADR 0004), and only when every other reading is explained by a rule pointing to it.
Rule = Callable[[Situation], Resolved | RuleTried | None]
