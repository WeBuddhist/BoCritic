"""Measure script-specific reading errors and write ``src/bocritic/data/confusions.tsv``.

Source: BDRC/tibetan-spelling-correction-dataset (CC0), annotator transcriptions of Ume and Uchen
manuscript pages against the reviewer's corrections. For each candidate pair, counts the syllables
where the annotator read one where the reviewer read the other, per 100,000 syllables of each script.
A pair applies to a script when that rate reaches ``THRESHOLD``.

    pip install pandas pyarrow
    hf download BDRC/tibetan-spelling-correction-dataset --type dataset --local-dir /tmp/spell
    python scripts/mine_confusions.py /tmp/spell/data
"""

from __future__ import annotations

import collections
import sys
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

from bocritic.classify import _syllables as syllables

THRESHOLD = 15.0
OUT = Path(__file__).parents[1] / "src" / "bocritic" / "data" / "confusions.tsv"

# The previous look-alike groups (Uchen OCR experience): always kept for Uchen.
_LEGACY = [set("ངཏདར"), set("ྔྟྡྲ"), set("གབ"), set("ྒྦ"), set("\u0f72\u0f7a\u0f7c\u0f80")]
LEGACY = {tuple(sorted((a, b))) for g in _LEGACY for a in g for b in g if a < b}

# Pairs with a visual explanation (look-alike letters, stacks or marks); phonetic substitutions
# (ཀ / ག, ཆ / ཚ...) are left to the homophone classes.
LOOKALIKE = [
    "པ ས", "ད རྒ", "ྒྱ ྡ", "ཊ ཌ", "ར ས", "མ ལ", "ྱ ྲ", "ྟ ྷ", "ྡ ྷ", "ྤ ྦ", "ང ཌ", "ྕ ྩ", "ཏ ར",
    "རྫ སྗ", "ཡ སྤ", "ན བ", "བ ས", "ྲ ླ", "མ ཡ", "དྲ ར", "ཆ མ", "ཁ ཕ", "ཏ སྟ", "ཡ ས",
    "ི ཾ", "ོ ཾ", "ེ ཾ", "ཻ ཾ", "ོ ཽ",
]  # fmt: skip
# Scribal contractions: ཾ for མ (གསུཾ = གསུམ), ཌ for གས (སོཌ = སོགས).
CONTRACTION = ["མ ཾ", "གས ཌ"]


def count(data: Path) -> tuple[dict[str, collections.Counter], dict[str, list[str]], collections.Counter]:
    frames = [pd.read_parquet(p) for p in sorted(data.glob("*.parquet"))]
    d = pd.concat(frames)
    scripts = d.batch_name.str.split("_").str[0]
    counts: dict[str, collections.Counter] = {"ume": collections.Counter(), "uchen": collections.Counter()}
    examples: dict[str, list[str]] = collections.defaultdict(list)
    syls: collections.Counter = collections.Counter()
    for script, src, tgt, err in zip(scripts, d.source, d.target, d.is_error, strict=True):
        sa, sb = syllables(tgt), syllables(src)
        syls[script] += len(sa)
        if not err:
            continue
        for op, i1, i2, j1, j2 in SequenceMatcher(None, sa, sb, autojunk=False).get_opcodes():
            if op != "replace" or i2 - i1 != j2 - j1:
                continue
            for x, y in zip(sa[i1:i2], sb[j1:j2], strict=True):
                ops = [o for o in SequenceMatcher(None, x, y, autojunk=False).get_opcodes() if o[0] != "equal"]
                if len(ops) == 1 and ops[0][0] == "replace":
                    _, a1, a2, b1, b2 = ops[0]
                    key = " ".join(sorted((x[a1:a2], y[b1:b2])))
                    counts[script][key] += 1
                    if len(examples[key]) < 3 and f"{x}/{y}" not in examples[key]:
                        examples[key].append(f"{x}/{y}")
    return counts, examples, syls


def main(data: Path) -> None:
    counts, examples, syls = count(data)

    def rate(script: str, key: str) -> float:
        return counts[script][key] * 1e5 / syls[script]

    rows = []
    candidates = [("lookalike", " ".join(p)) for p in sorted(LEGACY)]
    candidates += [("lookalike", " ".join(sorted(p.split()))) for p in LOOKALIKE]
    candidates += [("contraction", " ".join(sorted(p.split()))) for p in CONTRACTION]
    for kind, key in dict.fromkeys(candidates):
        a, b = key.split()
        scripts = [s for s in ("uchen", "ume") if rate(s, key) >= THRESHOLD or (s == "uchen" and (a, b) in LEGACY)]
        if not scripts:
            print(f"skipped {key}: {rate('uchen', key):.1f} / {rate('ume', key):.1f}", file=sys.stderr)
            continue
        rows.append([kind, a, b, ",".join(scripts), f"{rate('uchen', key):.1f}", f"{rate('ume', key):.1f}"])
        rows[-1].append(" ".join(examples[key]))
    header = [
        "# Script-specific reading errors, written by scripts/mine_confusions.py (do not edit by hand).",
        "# Source: BDRC/tibetan-spelling-correction-dataset (CC0), annotator vs. reviewer transcriptions;",
        f"# {syls['uchen']} Uchen and {syls['ume']} Ume syllables. Rates are per 100,000 syllables; a pair applies",
        f"# to a script from {THRESHOLD:g} (Uchen also keeps the earlier look-alike groups).",
        "# kind\ta\tb\tscripts\tuchen\tume\texamples",
    ]
    OUT.write_text("\n".join(header + ["\t".join(r) for r in rows]) + "\n", encoding="utf-8")
    print(f"wrote {len(rows)} pairs to {OUT}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
