# BoCritic

BoCritic turns a collated edition of a Tibetan text into a proposed critical edition: it classifies every place where the witnesses disagree and proposes the edition's text there, with the reason, for a human reviewer to accept or change.

## Language

### Input

**Witness**:
One version of the text: a block print, a manuscript, an e-text or an OCR output, with a siglum.
_Avoid_: Edition (when meaning one source), version, source

**Base witness**:
The witness whose text and layout the edition is shown in, and against whose reading every other reading is classified.
_Avoid_: Exemplar, reference text

**Collated edition**:
The witnesses aligned with one another, with every variant location and its readings. BoCritic's input; aligning the witnesses is collation, which BoCritic does not do.
_Avoid_: Vulgate

**Variant location**:
A maximal stretch of the text where at least one witness differs from the others.
_Avoid_: Disagreement, variance, diff, variant (alone), column

**Alignment**:
The witnesses' texts cut into tokens and set side by side, one row per position, before the differences are gathered into variant locations. One of the two inputs a collated edition is made from; the other is Pydurma's matrix, whose differing rows are already merged.
_Avoid_: Collation (which includes the variant locations)

**Different text**:
A file among the witnesses that is not a version of the text the others have, usually added by mistake. A noisy witness, a fragment and a collection that contains the text are not different texts.
_Avoid_: Outlier, bad witness, wrong edition

**Reading**:
What one witness has at a variant location, possibly nothing. Witnesses with identical readings are grouped.
_Avoid_: Variant, option, token

**Segment**:
The stretch of a witness's text from one shad to the next. It is the context in which each reading at a variant location is judged for fluency.
_Avoid_: Sentence, chunk, clause, window, segment in the sense of a stored piece of a collation

**Witness family**:
Witnesses that agree so often that they are copies of one exemplar, and so count as one vote.
_Avoid_: Group, cluster, family (alone)

### Classification

**Difference class**:
The category of the difference between a reading and the base witness's reading, from one closed taxonomy ranked from least to most substantive.
_Avoid_: Disagreement type, variant type, category

**Class group**:
A group of difference classes that are treated alike (surface, OCR and scribal, syntax, structural, residual).
_Avoid_: Class family, family (which means a witness family)

**Abbreviation**:
A difference class: one reading is a scribal contraction (*bsdus yig*) of the other, as ཐཾད for ཐམས་ཅད.
_Avoid_: Shorthand, contraction

**Archaic form**:
A difference class: one reading is an older spelling that has a modern equivalent, and the other is that equivalent.
_Avoid_: Old spelling, old Tibetan

**Variant spelling**:
A difference class: the readings are two accepted spellings of the same word. Unlike a homophone, neither is an error.
_Avoid_: Spelling variant, alternative spelling

**Homophone**:
A difference class: the readings sound the same but only one is the right spelling; a scribal error.
_Avoid_: Variant spelling

**Particle allomorph**:
A difference class: the readings are two forms of the same grammatical particle, and the right one is set by the letter before it.
_Avoid_: Particle disagreement (which also covers a different particle)

**Case marker change**:
A difference class: a particle is added, dropped or replaced by one of a different case, which changes the grammar.
_Avoid_: Particle disagreement

**Punctuation difference**:
Readings that are the same once shad, tsheg and head marks are set aside.
_Avoid_: Punctuation variant

**Formatting difference**:
Readings that are the same once spaces and line breaks are set aside.
_Avoid_: Layout variant, whitespace variant

**Sanskrit difference**:
A difference class: the readings are different transliterations of the same Sanskrit.
_Avoid_: Mantra variant

### Proposals

**Rule resolution**:
Choosing, among the readings at a variant location, the one the orthography rules prefer for its difference class. Only a reading some witness has can be chosen, and only when every other reading is explained by a rule pointing to it: when the preferred form is not among the readings (every reading archaic, say), or one reading differs for some other reason, no rule resolves the location.
_Avoid_: Rule-based fix, normalization

**Weighed proposal**:
Choosing the edition's text at a variant location no rule resolves: the reading with the highest combined score for support, fluency in context and spelling. It always chooses, even on a tie, and its resolution tag says how sure it was.
_Avoid_: Model fallback, vote

**Policy**:
The editor's settings for a run: how much support, spelling and each language model count in a weighed proposal, how readings that sound the same are ranked, and the confidence under which it is flagged for review.
_Avoid_: Config, preset, mode

**Endorsement**:
The ByT5 spell checker's correction of a reading's segment turning it into the segment with another reading in place: it endorses that other reading. Shown in the note's score breakdown; it does not count in the combined score.
_Avoid_: Spell-checker vote, correction

**Proposal**:
BoCritic's suggested text for a variant location, with its reason and confidence. A proposal is never a decision.
_Avoid_: Suggestion, prediction, choice

**Decision**:
A reviewer's choice of the edition's text at a variant location; made in the review app, never by BoCritic.
_Avoid_: Resolution, verdict

**Resolution tag**:
The label on every variant location saying how its text in the critical edition was settled: by which rule, or by weighing and how sure the weighing was. A rule's tag names what was chosen, not the difference class: `rule/shorthand_written_out` is the written-out form chosen over an abbreviation (the one place "shorthand" is used for it).
_Avoid_: Method, reason, provenance, source

**Editor's reading**:
Text for the edition that no witness has, always with an editorial type. Only a reviewer writes one; BoCritic never proposes it.
_Avoid_: Correction, emended reading, generated reading

**Editorial type**:
Why an editor's reading departs from the witnesses: standardisation (`st.`), correction (`corr.`), emendation (`em.`) or conjecture (`conj.`).
_Avoid_: Edit type, fix type

**Typographic conventions**:
The edition-wide rules for tsheg, shad and spacing, applied to the critical edition instead of choosing a witness's punctuation.
_Avoid_: Punctuation rules

**Critical edition**:
The text of the base witness with every proposal or decision applied, and a note at each variant location giving the readings it did not take.
_Avoid_: Vulgate, merged text, output text

**Note**:
The record, at one variant location of the critical edition, of the readings that were not chosen, with their witnesses and the location's resolution tag. Every variant location has one; the notes shown to a reader, without punctuation and formatting differences, are the apparatus.
_Avoid_: Footnote, apparatus entry, comment
