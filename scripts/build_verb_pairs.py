"""Write ``src/bocritic/data/verb_pairs.txt`` from Nathan Hill's verbinator.

The verbinator (``verbinator.xml`` in https://github.com/eroux/tibetan-verbs-database, CC0) says of a
verb that it is the causative of another (དཀྲུག of འཁྲུག), or the resultative of another (བཀུ of སྐུད):
the transitive and intransitive verbs of a pair (tha dad pa / tha mi dad pa). Each verb is written with
its forms as the verbinator gives them (present, past, future, imperative, the second suffix ད with and
without it), the intransitive one first. Not the pairs its transitivity labels contradict: the causative
of a transitive verb (སྐུར of འཁུར, both transitive), two intransitive verbs.

    python scripts/build_verb_pairs.py /path/to/tibetan-verbs-database/verbinator.xml
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from xml.etree import ElementTree

import pyewts

OUT = Path(__file__).parents[1] / "src" / "bocritic" / "data" / "verb_pairs.txt"
# the label before a verb in <causation>: whether the headword is the transitive verb of the pair
_ROLES = {"causative of": True, "active of": True, "resultative of": False}
_converter = pyewts.pyewts()


def _forms(wylie: str) -> list[str]:
    """The Unicode spellings of a verbinator form: ker(d) is ཀེར and ཀེརད; a trailing pa / ba goes."""
    wylie = re.sub(r"\s+[pb]a$", "", wylie.strip())
    if not re.fullmatch(r"[a-zA-Z'.]+(\([a-z]\))?", wylie):
        return []
    match = re.fullmatch(r"(.*)\((.)\)", wylie)
    spellings = [match[1], match[1] + match[2]] if match else [wylie]
    return [_converter.toUnicode(s).strip("་") for s in spellings]


def _role(label: str) -> bool | None:
    return _ROLES.get(re.sub(r"[\d.:\s]+$", "", re.sub(r"\d\.", "", label)).strip().lower())


def main(source: Path) -> None:
    paradigms: dict[str, list[str]] = {}  # headword -> its forms, the headword first
    links: list[tuple[str, str, bool]] = []  # (headword, other verb, whether the headword is transitive)
    transitivity: dict[str, set[str]] = {}  # headword -> "transitive", "intransitive" or both
    for entry in ElementTree.parse(source).getroot():  # noqa: S314 - a known file, given by hand
        head = entry.find("headword/orth")
        if head is None or not head.text or not (spellings := _forms(head.text)):
            continue
        headword = spellings[0]
        forms = paradigms.setdefault(headword, [headword])
        for tense in ("pres", "past", "fut", "imp"):
            for orth in entry.findall(f"{tense}/orth"):
                forms += [f for f in _forms(orth.text or "") if f not in forms]
        for label in entry.findall("transitivity/label"):
            transitivity.setdefault(headword, set()).add((label.text or "").strip(" :").lower())
        causation = entry.find("causation")
        role = None
        for child in causation if causation is not None else ():
            if child.tag == "label":
                role = _role(child.text or "")
            elif child.tag == "orth" and role is not None and (other := _forms(child.text or "")):
                links.append((headword, other[0], role))
    pairs: dict[frozenset[str], tuple[str, str]] = {}
    for headword, other, causative in links:
        pair = (other, headword) if causative else (headword, other)
        if (
            headword == other
            or transitivity.get(pair[0]) == {"transitive"}
            or transitivity.get(pair[1]) == {"intransitive"}
        ):
            continue
        pairs.setdefault(frozenset(pair), pair)
    lines = sorted(
        ", ".join(paradigms.get(intransitive, [intransitive]))
        + "\t"
        + ", ".join(paradigms.get(transitive, [transitive]))
        for intransitive, transitive in pairs.values()
    )
    header = (
        "# The intransitive and transitive verbs of a pair (tha mi dad pa / tha dad pa): a form of one read for a\n"
        "# form of the other is a verb_transitivity variant (གྱུར / བསྒྱུར). One pair per line, the forms of each\n"
        "# verb comma-separated, the intransitive one first, tab-separated.\n"
        "# Written by scripts/build_verb_pairs.py from Nathan Hill's verbinator (CC0,\n"
        "# https://github.com/eroux/tibetan-verbs-database): its causative, active and resultative links.\n"
    )
    OUT.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(lines)} pairs to {OUT}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
