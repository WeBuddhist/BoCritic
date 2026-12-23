"""BoOrtho's orthography rules: the written-out form over an abbreviation, the modern form over an
archaic one, BoOrtho's target among variant spellings (ADR 0006).

A reading is chosen when BoOrtho maps every other reading onto it (each of their differing words
is a source of an entry whose target is the chosen reading's word there, tsheg, shad and spaces
set aside), whatever its support. Ambiguous entries, among them variant-spelling pairs whose
direction BoOrtho has not decided, do not choose. When several readings could be chosen (they
differ only in typography), the best supported is.
"""

from __future__ import annotations

from ..families import tie_key
from ..lexicons import Lookup, Relation
from ..result import ResolutionTag, RuleTried, RuleUse
from ..taxonomy import most_substantive
from .core import MIXED, Resolved, Situation

TAGS = {
    "abbreviation": ResolutionTag.RULE_SHORTHAND_WRITTEN_OUT,
    "archaic": ResolutionTag.RULE_MODERN_SPELLING,
    "variant_spelling": ResolutionTag.RULE_PREFERRED_SPELLING,
}
# What each rule prefers, for a note saying no witness has it.
PREFERRED = {"abbreviation": "written-out form", "archaic": "modern form", "variant_spelling": "target spelling"}

AMBIGUOUS = "BoOrtho's entry is ambiguous"
UNDECIDED = "BoOrtho has not decided the direction of the variant spelling"


def orthography(situation: Situation) -> Resolved | RuleTried | None:
    texts = situation.texts
    n = len(texts)
    relations = {
        (q, c): situation.lexicons.relation(situation.left, texts[q], texts[c], situation.right)
        for q in range(n)
        for c in range(n)
        if q != c
    }
    lookups = [x for r in relations.values() for x in r.onto + r.back + r.stray]
    if not lookups:
        return None

    def onto(c: int) -> list[Lookup]:
        return list(dict.fromkeys(x for q in range(n) if q != c for x in relations[q, c].onto))

    def chosen_by_rule(c: int, strict: bool) -> bool:
        """Whether BoOrtho maps every other reading onto ``c`` (``strict``: by unambiguous entries)."""
        return bool(onto(c)) and all(_points_to(relations[q, c], strict) for q in range(n) if q != c)

    candidates = [c for c in range(n) if chosen_by_rule(c, strict=True)]
    if candidates:
        chosen = max(candidates, key=lambda c: (tie_key(situation.support(c)), -c))
        used = onto(chosen)
        return Resolved(
            chosen,
            TAGS[_kind(used)],
            tuple(RuleUse(x.kind, x.entry, x.source, x.target) for x in used),
        )

    blocked = [x for c in range(n) if chosen_by_rule(c, strict=False) for x in onto(c) if x.ambiguous]
    if blocked:
        reason = UNDECIDED if any(x.undecided for x in blocked) else AMBIGUOUS
        return _tried(blocked, reason)
    attested = {x for r in relations.values() for x in r.onto}
    unattested = [x for r in relations.values() for x in r.stray if x not in attested]
    if unattested:
        kind = _kind(unattested)
        return _tried(unattested, f"no witness has the {PREFERRED[kind]}")
    return _tried(lookups, MIXED)


def _points_to(relation: Relation, strict: bool) -> bool:
    """Whether every difference is a word BoOrtho maps onto the other reading's, and nothing maps
    the other way or elsewhere."""
    return (
        relation.explained
        and not relation.back
        and not relation.stray
        and not (strict and any(x.ambiguous for x in relation.onto))
    )


def _kind(lookups: list[Lookup]) -> str:
    kind = most_substantive(x.kind for x in lookups)
    assert kind is not None
    return kind


def _tried(lookups: list[Lookup], reason: str) -> RuleTried:
    return RuleTried(_kind(lookups), reason, tuple(dict.fromkeys(x.entry for x in lookups)))
