# How it works

`propose_edition` runs these stages in order. Each is timed by `bocritic.timing.stopwatch` under the name in brackets.

![Flow diagram: Pydurma's token matrix goes through reading, classification, witness families, rules, weighing and edition building, and comes out as a CriticalEdition with its text, notes and version stamp](_assets/pipeline.svg)

Red marks a proposal on its way into the edition. Dashed boxes are optional or outside the main path. Grey areas are outside BoCritic.

## 1. Reading (`reading`)

This happens when the `Collation` is made, before `propose_edition`. The alignment or matrix is read as plain lists: BoCritic does not import Pydurma (ADR 0005). From an alignment, BoCritic cuts the differing rows into one **variant location** per change; in Pydurma's matrix, each row where the witnesses' texts differ is one (ADR 0009). Witnesses with identical text there are grouped into one **reading**, the base witness's first. Readings are cut from the original texts at each cell's `start:end`, which keeps every character and each reading's place in its witness. The base text is also split into **segments**, from one shad to the next, which are the context each reading is judged in.

## 2. Classification (`classification`)

Every reading gets its **difference classes** against the base reading, from one closed taxonomy ranked from least to most substantive (see the [Reference](reference.md#difference-classes)). The classifier is carried over from pydurma-ui; which letters look alike depends on the witnesses' scripts, and compounds are also looked for across neighbouring locations (ADR 0012). BoOrtho's lexicons add `abbreviation`, `archaic` and `variant_spelling` where they map one reading's word onto the other's (ADR 0002). botok's Sanskrit marking adds `sanskrit` for different transliterations of the same Sanskrit.

## 3. Witness families (`families`)

Witnesses that agree on at least 90% of the variant locations are grouped into a **witness family** by average linkage, as long as more than three families remain. A witness's lone readings and readings that differ from the base only in typography are left out of the count. A family counts as one vote, split among its members, so that five copies of one exemplar do not outvote two independent witnesses.

## 4. Rules (`rules`)

The rules are tried in order. The first that can choose settles the location:

1. **Typography**: a punctuation or formatting difference keeps the base witness's text. The typographic conventions are applied to the whole edition afterwards.
2. **Orthography**: the written-out form over an abbreviation, the modern form over an archaic one, and BoOrtho's target among variant spellings. This happens only when BoOrtho maps every other reading onto the chosen one, and it overrides support (ADR 0006).
3. **Particle**: the only reading whose particles BoOrtho's particle rules accept in context.
4. **Sanskrit majority**: among transliterations of the same Sanskrit, the reading with the most family votes. Sanskrit follows the tradition, not Tibetan spelling.

A rule only ever chooses a reading some witness has (ADR 0004). When the preferred form is not among the readings, or a reading differs for another reason too, the rule records why it could not choose. The location then goes to weighing, and the reason appears in its note.

## 5. Weighing (`weighing`, `validity`, `kenlm`, `byt5`)

Every location no rule settled is weighed. Each reading's combined score is its family support times the mean of the relative weighers, over 100. The run's `Policy` can make any of them count for more or less, support included (ADR 0010). Where all the readings sound the same, KenLM ranks them and support counts for less (ADR 0013):

- **Syllable validity** always: 100 for well-formed syllables, down to 70 when all are invalid.
- **KenLM** when a model is given: the reading's fluency in its segment, scaled so the best reading gets 100.
- **ByT5** when the spell checker is given: how likely it is to leave the segment unchanged with the reading in place, scaled the same way. It counts as much as KenLM.

A weigher that cannot judge a reading abstains and is left out of the mean. All three abstain on a reading with no syllable, and ByT5 also on a segment it cannot read. ByT5 can also **endorse** a reading, when it corrects another reading's segment into this one's. Endorsements are off by default because they are much slower, and they are shown in the note, not counted.

In a segment with several weighed locations, they are weighed left to right (ADR 0007). Each is judged with the text before it as already proposed, and the text after it only up to the next weighed location. Rule resolutions are applied to the whole segment first, so they count on both sides.

Weighing always proposes a reading (ADR 0008). Its tag says how sure it was: `weighed/clear_winner`, `weighed/support_disputed`, `weighed/low_confidence`, or `weighed/equal_scores`, where the base reading is kept. The last three are flagged for review.

## 6. Edition (`edition`)

The proposals are applied to the base text, the typographic conventions are set, and each variant location gets its **note**: the readings, their witnesses, classes and support, the resolution tag, and either the rule and BoOrtho entry it went by or the score breakdown and the rules that could not choose. A version stamp records the BoCritic, BoOrtho, taxonomy and model versions, and the policy, that produced the result.

## What BoCritic does not do

- **Collate.** Pydurma aligns the witnesses. Before that, `check_witnesses` can tell whether they are versions of the same text (ADR 0011).
- **Propose an editor's reading.** Text no witness has is the reviewer's to write (ADR 0004).
- **Make a diplomatic edition.** It always proposes one standardised edition. The witnesses' own spellings stay in the notes (ADR 0006).
- **Store or review decisions.** pydurma-ui calls BoCritic and keeps storage, review and export (ADR 0001).

The decisions are recorded in full in [`docs/adr`](https://github.com/WeBuddhist/BoCritic/tree/main/docs/adr).
