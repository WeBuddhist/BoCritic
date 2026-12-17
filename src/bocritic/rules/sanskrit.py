"""The Sanskrit rule: Sanskrit transliteration follows the tradition, not Tibetan spelling, so where
the readings are Sanskrit differences (stacking differences among them) the reading with the most
votes, one per witness family, is chosen (``rule/sanskrit_majority``). Readings that differ only
in typography vote together. A tie is left to weighing.
"""

from __future__ import annotations

from ..classify import classify
from ..result import ResolutionTag, RuleTried, RuleUse
from ..sanskrit_detection import SANSKRIT
from ..taxonomy import TYPOGRAPHY
from .core import Resolved, Situation

RULE = "sanskrit_majority"
CLASSES = frozenset({SANSKRIT, "stacking"})
MIXED = "a reading differs for another reason"
_ENDS = "་༌།༎ \n\t"


def sanskrit_majority(situation: Situation) -> Resolved | RuleTried | None:
    classes = [set(cs) - TYPOGRAPHY for cs in situation.classes]
    if not any(cs & CLASSES for cs in classes):
        return None
    if any(cs - CLASSES for cs in classes):
        return RuleTried(RULE, MIXED)

    groups = _groups(situation.texts)
    readings = situation.location.readings
    votes = [situation.families.votes(w for k in group for w in readings[k].witnesses) for group in groups]
    families = len(situation.families.members)
    top = max(round(v, 9) for v in votes)
    leaders = [i for i, v in enumerate(votes) if round(v, 9) == top]
    most = _count(votes[leaders[0]], families)
    if len(leaders) > 1:
        return RuleTried(RULE, f"the Sanskrit readings tie: {most} of {families} family votes each")

    winner = groups[leaders[0]]
    chosen = _representative(situation, winner)
    used = tuple(
        RuleUse(
            RULE,
            f"family votes {most} to {_count(v, families)}",
            _word(situation.texts[_representative(situation, group)]),
            _word(situation.texts[chosen]),
        )
        for group, v in zip(groups, votes)
        if group is not winner
    )
    return Resolved(chosen, ResolutionTag.RULE_SANSKRIT_MAJORITY, used)


def _groups(texts: list[str]) -> list[list[int]]:
    """The readings (indices), those that differ only in typography together, base's first."""
    groups: list[list[int]] = []
    for i, text in enumerate(texts):
        group = next((g for g in groups if set(classify(texts[g[0]], text)) <= TYPOGRAPHY), None)
        if group is None:
            groups.append([i])
        else:
            group.append(i)
    return groups


def _representative(situation: Situation, group: list[int]) -> int:
    """The base's reading if it is in ``group``, else the best supported (the earliest on a tie)."""
    return max(group, key=lambda k: (k == 0, round(situation.support(k), 9), -k))


def _count(share: float, families: int) -> str:
    return f"{round(share * families, 2):g}"


def _word(text: str) -> str:
    return text.strip(_ENDS)
