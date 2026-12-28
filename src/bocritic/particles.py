"""Particles: which syllables are case markers and other particles, the stems they attach to, and
whether a particle's form agrees with the syllable before it.

Carried over from pydurma-ui's classifier. ``fits`` only serves to flag a reading (``Difference``): which
particle is right is for BoOrtho's rules to say (ADR 0002, ``rules/particle.py``).
"""

from __future__ import annotations

from .tibetan import is_valid_syllable

_CASE_GROUPS = {
    "genitive": ["གི", "ཀྱི", "གྱི", "འི", "ཡི"],
    "agentive": ["གིས", "ཀྱིས", "གྱིས", "ཡིས"],
    "la_don": ["སུ", "ར", "རུ", "དུ", "ཏུ"],
    "la": ["ལ"],
    "na": ["ན"],
    "nas": ["ནས"],
    "las": ["ལས"],
    "topic": ["ནི"],
    "concessive": ["ཀྱང", "ཡང", "འང"],
    "continuative": ["སྟེ", "ཏེ", "དེ"],
    "conjunctive": ["ཅིང", "ཞིང", "ཤིང"],
    "quotative": ["ཅེས", "ཞེས", "ཤེས"],
    "indefinite": ["ཅིག", "ཞིག", "ཤིག"],
    "disjunctive": ["གམ", "ངམ", "དམ", "ནམ", "བམ", "མམ", "འམ", "རམ", "ལམ", "སམ", "ཏམ"],
    "final": ["གོ", "ངོ", "དོ", "ནོ", "བོ", "མོ", "འོ", "རོ", "ལོ", "སོ", "ཏོ"],
    "comitative": ["དང"],
}
PARTICLE_GROUP = {p: group for group, forms in _CASE_GROUPS.items() for p in forms}
# Nominalizer པ/བ (and its case-marked forms): the choice depends on the preceding syllable.
PA_BA_PARTICLES = {f"{c}{s}" for c in "པབ" for s in ("", "ར", "ས", "འི", "འོ", "འམ", "འང", "ོ", "ོར", "ོས", "ོའི")}
_ATTACHED = ("འིའོ", "འིའམ", "འིའང", "འོའམ", "འོའང", "འི", "འོ", "འམ", "འང", "ས", "ར")


def is_particle(s: str) -> bool:
    return s in PARTICLE_GROUP or s in PA_BA_PARTICLES


def attached_stems(s: str) -> set[str]:
    stems: set[str] = set()
    for suffix in _ATTACHED:
        if s.endswith(suffix) and len(s) > len(suffix):
            stem = s[: -len(suffix)]
            stems.update((stem, stem + "འ"))
    return stems


def particle_stems(s: str) -> set[str]:
    """The stems ``s`` can be with an attached case marker (བོས, བོར -> བོ). The markers only attach
    to a syllable without a suffix: in བཞགས or བབས the ས is a second suffix."""
    stems = set()
    for suffix in _ATTACHED:
        if s.endswith(suffix) and len(s) > len(suffix):
            stem = s[: -len(suffix)]
            if is_valid_syllable(stem + "འ"):  # དགའ + ར is written དགར
                stems.add(stem + "འ")
            if _open(stem):
                stems.add(stem)
    return stems


def _open(stem: str) -> bool:
    """Whether a syllable has no suffix: it ends with a vowel sign or a subjoined letter, or it is
    a single letter."""
    last = stem[-1]
    return "ཱ" <= last <= "྄" or "ྐ" <= last <= "ྼ" or len(stem) == 1


# The form a particle takes after a syllable, by the syllable's last letter ("" for a vowel or འ).
_FORMS: dict[str, dict[str, str]] = {
    "genitive": {**dict.fromkeys("གང", "གི"), **dict.fromkeys("དབས", "ཀྱི"), **dict.fromkeys("ནམརལ", "གྱི")},
    "agentive": {**dict.fromkeys("གང", "གིས"), **dict.fromkeys("དབས", "ཀྱིས"), **dict.fromkeys("ནམརལ", "གྱིས")},
    "conjunctive": {**dict.fromkeys("གདབ", "ཅིང"), "ས": "ཤིང", **dict.fromkeys("ངནམརལ", "ཞིང"), "": "ཞིང"},
    "quotative": {**dict.fromkeys("གདབ", "ཅེས"), "ས": "ཤེས", **dict.fromkeys("ངནམརལ", "ཞེས"), "": "ཞེས"},
    "indefinite": {**dict.fromkeys("གདབ", "ཅིག"), "ས": "ཤིག", **dict.fromkeys("ངནམརལ", "ཞིག"), "": "ཞིག"},
    "la_don": {"ས": "སུ", **dict.fromkeys("གབ", "ཏུ"), **dict.fromkeys("ངདནམརལ", "དུ")},
}
_FORMS_AFTER_A_VOWEL = {"genitive": {"འི", "ཡི"}, "agentive": {"ས", "ཡིས"}, "la_don": {"ར", "རུ"}}


def fits(before: str, particle: str) -> bool | None:
    """Whether ``particle`` has the form that goes after the syllable ``before`` (ཅིང after སྤྲུལ has not,
    ཞིང has; པ after འབྲེལ has not, བ has); ``None`` when there is no such rule or no valid syllable before."""
    if not is_valid_syllable(before):
        return None
    last = _last_letter(before)
    if particle in PA_BA_PARTICLES:
        return (particle[0] == "པ") == (last != "" and last in "གདནབམས")
    group = PARTICLE_GROUP.get(particle, "")
    if group not in _FORMS:
        return None
    if not last and group in _FORMS_AFTER_A_VOWEL:
        return particle in _FORMS_AFTER_A_VOWEL[group]
    return _FORMS[group].get(last) == particle


def _last_letter(syllable: str) -> str:
    """The letter a particle after ``syllable`` agrees with: its suffix, "" after a vowel or འ."""
    letters = [c for c in syllable if "ཀ" <= c <= "ཬ"]
    return "" if not letters or _open(syllable) or letters[-1] == "འ" else letters[-1]
