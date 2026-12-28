# One collation type, and read alignments as well as Pydurma's matrix

Extends ADR 0005.

Every step of BoCritic works on a `Collation`: the witnesses' texts and sigla, and the variant locations with each witness's span. It can be made in two ways, both from plain data and without importing Pydurma:

- `Collation.from_matrix`, from Pydurma's post-processed matrix, as before. Each row that differs is one location.
- `Collation.from_alignment`, from the alignment before that post-processing: one `(start, end)` span or `None` per witness and row. BoCritic finds the locations itself, with the location finder moved from pydurma-ui.

We added the second because pydurma-ui's reviewers' decisions are anchored on its locations, so BoCritic has to give the same ones, and because finer locations keep line breaks and shads from splitting the votes. It is the one to prefer.

An alignment must cover every witness's whole text in order. Text it left out would disappear from the comparison without a trace, so it is refused.

`propose_edition` now takes a `Collation` in place of the matrix, texts and sigla.

## How the two differ

Both start from the same aligned rows, about one per syllable, and both join neighbouring rows that differ. Then:

- **Pydurma's matrix** stops there. It also joins any row with a gap to the row before it, even when that row is the same in every witness.
- **`from_alignment`** cuts the joined rows again at each syllable or shad that all witnesses share, and sets the line breaks, spaces and shads around a changed word apart.

| Case | Texts (⏎ is a line break) | Matrix | Alignment |
| --- | --- | --- | --- |
| Words added | རྒྱལ་པོ་ཡིན / རྒྱལ་པོ་ཆེན་པོ་ཡིན | པོ་ / པོ་ཆེན་པོ་ | nothing / ཆེན་པོ་ |
| A line break near a change | རོལ་ཏུ་ / རོལ་⏎དུ་ / རོལ་དུ་ | one location, three readings | the line break; then ཏུ་ / དུ་ |
| Two changed words side by side | དང་དགེ་ / ལ་བགེ་ | one location | one location |
| Two changed words apart | ནི་རྒྱལ་པོ་ཆེན་པོ་ / གི་རྒྱལ་པོ་ཆེན་མོ་ | two locations | two locations |
| A compound written out | རྣམ་པར་ཐར་པ་ / རྣམ་ཐར་ | one location | two: པར་ dropped, པ་ dropped |

So a location from an alignment is not always a single change: with no shared syllable between them, two changed words stay together.

## Why finer locations help

In the line-break case, two witnesses out of three have དུ་. In the matrix they have different readings, རོལ་⏎དུ་ and རོལ་དུ་, and each gets one vote. With the line break apart, དུ་ gets both.

This is most of the gain. On the demos, without a language model:

| | tilo-naro | zla-od-gzhon-nu | zab-mo-nang-don |
| --- | ---: | ---: | ---: |
| Locations, matrix | 661 | 312 | 3,165 |
| Locations, alignment | 907 | 504 | 5,936 |
| Low confidence, matrix | 61 | 35 | 252 |
| of which some readings differ only in marks or line breaks | 44 | 32 | 235 |
| Low confidence, alignment | 28 | 12 | 39 |

Unrelated changes in one row are not the reason: only 43 of the 4,138 matrix locations hold two or more changed words.

The two never contradict each other. Every location from the alignment lies within exactly one from the matrix, in every witness.

## What it costs

- **Locations are settled apart**, so together they can give a text no witness has. This happens three times on the demos, once as a plain mistake, ཡིནཏེ for ཡིན་ཏེ (ADR 0004).
- **A compound is cut up**, so it has to be looked for across neighbouring locations (ADR 0012).
