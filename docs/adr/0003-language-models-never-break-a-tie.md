---
status: superseded by ADR-0008
---

# Language models never break a tie

A weighed proposal is made only when one reading has more support than every other (by witness families and by witnesses) and at least 60% confidence. KenLM and ByT5 scores are always computed and shown to the reviewer, but on a tie or below the threshold the variant location is left undecided for review. In pydurma-ui's expert review of the zla-od-gzhon-nu demo, 16 proposals made by weighing alone came down to 1 under this rule, and 3 of the 16 had been wrong, most of them on 3:3 splits between two traditions.
