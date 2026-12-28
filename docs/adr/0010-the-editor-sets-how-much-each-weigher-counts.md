# The editor sets how much each weigher counts

Extends ADR 0008.

Reviewers report that the reading most witnesses have is not necessarily better than the one KenLM or ByT5 prefers. The combined score multiplied support by the mean of the other weighers, so with a clear majority the models could rarely win. How much each weigher counts is now part of the run's `Policy`, and is recorded in the version stamp:

- `validity`, `kenlm` and `byt5` weigh the mean of the three.
- `support` is the power the share of the votes is raised to: 1 counts it in full, 0.5 brings a majority and a minority closer, 0 leaves it out. A power, because support multiplies the mean: multiplying it by a constant would change nothing.
- `min_confidence` is the confidence under which a proposal is tagged for review.

The defaults give the same proposals as before. On the three demos with KenLM, halving `support` changes 99 of 1,032 weighed proposals, and leaving it out 208. We have not measured which are better: that needs the reviewers' own decisions to compare with, and is what should decide on new defaults.

Two consequences:

- No other weigher can judge an omission, so it has only its support to go by. Where a reading is an omission, support counts in full at least; otherwise omissions would win everywhere once support is left out.
- `weighed/support_disputed` keeps its meaning when support counts for less, so more proposals carry it: the reviewer sees where the models went against the majority. It is not used when support is left out.

The rules still come before any weighing (ADR 0006).
