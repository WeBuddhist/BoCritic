# One collation type, and read alignments as well as Pydurma's matrix

Extends ADR 0005.

Every step of BoCritic works on a `Collation`: the witnesses' texts and sigla, and the variant locations with each witness's span. It can be made in two ways, both from plain data and without importing Pydurma:

- `Collation.from_matrix`, from Pydurma's post-processed matrix, as before. Pydurma has already merged consecutive differing rows, so each location is one merged row.
- `Collation.from_alignment`, from the alignment before that merge: one `(start, end)` span or `None` per witness and row. BoCritic then finds the locations itself, one per change, with the location finder moved from pydurma-ui.

We added the second because the two applications disagreed on what a variant location is, so neither could use the other's results: on the demo zab-mo-nang-don, pydurma-ui has 5,936 locations and the merged matrix 3,165, and only 1,415 cover the same base text. A merged row often holds several unrelated changes. No reading then explains the whole difference, and the location is weighed as one block: finer locations bring the proposals tagged as low confidence from 252 down to 39 on that demo. pydurma-ui's decisions are also anchored on its locations, so BoCritic has to give the same ones.

An alignment must cover every witness's whole text in order. Text it left out would disappear from the comparison without a trace, so it is refused.

`propose_edition` now takes a `Collation` in place of the matrix, texts and sigla.
