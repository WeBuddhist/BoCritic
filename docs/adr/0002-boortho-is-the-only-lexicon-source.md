# BoOrtho is the only source of orthography lexicons

Abbreviations, archaic forms, variant spellings and particle rules come from BoOrtho alone, as BoOrtho is today. BoCritic keeps no word lists of its own for these classes and does not copy pydurma-ui's (`shorthands.tsv`, `particles_bo.txt`, `compounds.tsv`). An entry those lists have and BoOrtho lacks is missing from BoCritic until BoOrtho adds it. Two lists of the same facts would disagree sooner or later, and BoOrtho already has the lexicon format, the checks and the ambiguity flags.

## Examples

| Base / other reading | In BoOrtho? | What BoCritic does |
| --- | --- | --- |
| ཐམས་ཅད / ཐཾད | yes (`abbreviation.tsv`) | `abbreviation`; the rule writes it out |
| གསུམ / གསུཾ | no | `unfolded_1to1`; weighed like any other difference |
| ཁ་མེད / ཁ་མྱེད | yes (`archaic.tsv`) | `archaic`; the rule takes the modern form |
| མེད / མྱེད alone | no | not known to be archaic; weighed |

The cost is real. Of the 3,759 shorthands in pydurma-ui's list, BoCritic classes 480 as abbreviations without it. BoOrtho's archaic list has 156 entries, most of them whole words, and lacks such common forms as མྱེད, མྱི and སྩོགས on their own.

Updated 2026-12-28: a caller can pass its own abbreviations and compounds, to class readings but never to settle a location (ADR 0012).
