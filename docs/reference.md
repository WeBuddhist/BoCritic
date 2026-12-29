# Reference

The package exports `check_witnesses`, `WitnessCheck`, `WitnessMatch`, `Collation`, `propose_edition`, `Policy`, `Weights`, `classify_collation`, `classify_readings`, `Difference`, `WordLists`, `SCRIPTS`, `CriticalEdition`, `Models`, `Scorer`, `SPELL_CHECKER`, `SpellCheckerUnavailable`, `CLASSES` (every difference class with its group, least substantive first) and `TAXONOMY_VERSION`. The terms used here are defined in the [glossary](https://github.com/WeBuddhist/BoCritic/blob/main/GLOSSARY.md).

## `check_witnesses(texts, sigla) -> WitnessCheck`

Whether the witnesses are versions of the same text, from the texts alone: run it before collating, to find a file added by mistake. It takes a few seconds for six witnesses of 250,000 syllables.

| Field | Meaning |
| --- | --- |
| `witnesses` | One `CheckedWitness` per text: its `siglum`; its `match` (below); `own`, the share (0–1) of its content the text's other witnesses have; and `covered`, the share of theirs that it has. |
| `suspects` | The sigla of the witnesses that look like a different text. |
| `text_found` | Whether one group of witnesses is larger than any other. If not, there is a wrong file but nothing says which. |
| `groups` | The witnesses that have a text in common, by sigla, the largest group first. |
| `shared` | `shared[i][j]`: the share of witness i's content that witness j has. |
| `to_dict()` | The result as plain data. |

| `match` | Meaning |
| --- | --- |
| `same_text` | A version of the text most witnesses have, however noisy. |
| `part_of_text` | A fragment, or a file cut short. |
| `contains_more` | The text and much else: a collection, or a commentary quoting it. |
| `different_text` | Another text. |
| `unclear` | The witnesses don't match, and no text has more of them than any other. |
| `too_short` | Too few syllables to tell. |

## `Collation`

The collated edition: `texts`, `sigla`, `locations` and `scripts`, base witness first.

- **`Collation.from_alignment(rows, texts, sigla, scripts=())`** reads an alignment: one row per aligned position, one `(start, end)` span or `None` per witness, base witness in column 0. BoCritic cuts it into one variant location per change. Each witness's spans must cover its whole text in order.
- **`Collation.from_matrix(matrix, texts, sigla, scripts=())`** reads Pydurma's post-processed token matrix: `(start, end, position_increment, normalized_string)` or `None` per witness and row. Pydurma has already merged consecutive differing rows, so the locations are coarser.

`texts` are the witnesses' original texts, which readings are cut from. `scripts` is each witness's script, `uchen` or `ume` (`SCRIPTS`), which says what letters look alike; without it, every witness is read as Uchen. Both raise `ValueError` when the rows, texts, sigla and scripts don't match.

## `propose_edition(collation, models=None, policy=Policy()) -> CriticalEdition`

| Parameter | Type | Meaning |
| --- | --- | --- |
| `collation` | `Collation` | The collated edition. |
| `models` | `Models \| None` | The language models to weigh with. Without them, weighing runs on support and syllable validity. |
| `policy` | `Policy` | How much each weigher counts, and when a proposal is tagged for review. |

## `Policy` and `Weights`

`Policy(weights=Weights(), min_confidence=60, homophones=KENLM_RANKS)`. A weighed proposal with less than `min_confidence` percent of its location's scores is tagged `weighed/low_confidence`.

`Weights(support=1, validity=1, kenlm=1, byt5=1)`:

- `validity`, `kenlm` and `byt5` weigh the mean of those three scores; only their proportions matter. A weigher at 0 is shown but not counted; to skip a model, leave it out of `Models`.
- `support` is the power the reading's share of the votes is raised to. At 1 it counts in full, at 0.5 a majority and a minority come closer together, at 0 only the other weighers count. At a location where a reading is an omission, which no other weigher can judge, it counts in full at least.

`homophones` are the weights where every reading is a homophone of the base's (classes `homophone_strict` or `homophone`, with or without look-alike letters, but not another form of the verb) and KenLM scored them all. `KENLM_RANKS` is `Weights(support=0.5, validity=0, kenlm=1, byt5=0)`: KenLM ranks the readings, and the witnesses decide where it hesitates. `None` weighs these locations like the others ([ADR 0013](https://github.com/WeBuddhist/BoCritic/blob/main/docs/adr/0013-kenlm-ranks-homophones.md)).

## `classify_collation(collation, lists=WordLists()) -> list[list[Difference]]`

How every reading differs from the base witness's, without a run: one list per location, one `Difference` per reading.

| `Difference` | Meaning |
| --- | --- |
| `classes` | The difference classes, least substantive first (`()` for a reading that is the same as the base's). |
| `forms` | Which form the reading has, for the classes that oppose two: `("abbreviation", "expanded")` or `"contracted"`, `("stacking", "stacked")` or `"split"`. Left out when it has both. |
| `validity_mismatch` | Whether a syllable is valid Tibetan, or a particle agrees with the syllable before it, in only one of the two readings. |

`WordLists(abbreviations, compounds)` gives the classifier words BoOrtho doesn't have, as `(written out, contracted)` pairs: `("ཐམས་ཅད", "ཐཾད")`, `("རྣམ་པར་ཐར་པ", "རྣམ་ཐར")`. They never settle a location: the rules go by BoOrtho alone.

## `classify_readings(base_text, locations, scripts=None, lists=WordLists()) -> list[list[Difference]]`

The same for locations given one by one: for a caller that joins or splits locations, or rewrites readings, afterwards. Each location is `((start, end), readings)`: its span in the base witness's text and its readings, the base witness's first. `scripts` gives, for each reading of each location, the scripts of the witnesses that have it. Compounds are found within a location only, not across neighbouring ones.

Pass every location in one call: BoOrtho's lexicons are read again on each. Raises `ValueError` for a span outside the text, a location without readings, or scripts that don't match the readings.

## `Models`

| Field | Meaning |
| --- | --- |
| `kenlm` | A `Scorer`, the path to a KenLM binary model, loaded memory-mapped, or a Hugging Face repository as `repo@revision`. `LANGUAGE_MODEL` is the one BoCritic was tested with. Needs the `models` extra. |
| `byt5` | The ByT5 spell checker: an object with the `Scorer` methods and `correct(texts)`, or where to load it from (below). |
| `byt5_endorse` | Also correct every segment, to record endorsements. Much slower; `False` by default, so that ByT5 only scores. |

`byt5` can be given as:

- **A Hugging Face repository**, `repo` or `repo@revision`. `SPELL_CHECKER` is the pinned revision BoCritic was tested with. The token comes from `HF_TOKEN` or a stored login. Needs the `models` extra.
- **A local copy** of the model repository, or its `ct2-int8` directory. Needs the `models` extra.
- **The URL of the spell checker service**, with its token in `BOCRITIC_BYT5_TOKEN` if it needs one. Nothing is loaded locally, but the segments being weighed are sent to the service. A request that fails is tried three times, up to 2 minutes each; then the run raises `SpellCheckerUnavailable`, and the caller can run again without `byt5`. A request the service refuses (a wrong token) is not tried again.

## `Scorer`

The protocol a language model sits behind, so tests and other hosts can pass their own:

```python
class Scorer(Protocol):
    model: str                                                    # named in the version stamp
    def score(self, texts: Sequence[str]) -> list[float | None]: ...  # log10 probability, None if unreadable
```

## `CriticalEdition`

| Field or method | Meaning |
| --- | --- |
| `text` | The critical text: the base witness's text with every proposal applied and the typographic conventions set. |
| `notes` | One `Note` per variant location, in text order. |
| `sigla` | The witnesses' sigla. |
| `base` | The base witness's column (always `0`). |
| `families` | The witness families found for this run, each a tuple of sigla. |
| `stamp` | A `VersionStamp`: the `bocritic` and `boortho` versions (with their Git commits when installed from Git), the `taxonomy` version, the `models` used and the `policy`. When it changes, a caller can offer a re-run. |
| `render()` | The critical text with `[n]` note markers, then the apparatus. Punctuation and formatting differences (`rule/punctuation_or_spacing_only`) are left out. |
| `to_dict()`, `to_json(**kwargs)` | The edition as plain data. Derived values (`review`, `difference_class`, `abstained`) are written out too. |
| `from_dict(data)`, `from_json(text)` | Read it back. |

### `Note`

| Field | Meaning |
| --- | --- |
| `rows` | The rows of the matrix or alignment the variant location is in (several locations can come from the same rows of an alignment). |
| `start`, `end` | Where the proposed reading sits in `CriticalEdition.text` (equal for an omission). |
| `readings` | Every reading, as `NoteReading`s, the base witness's first. |
| `tag` | The `ResolutionTag`. |
| `weighing` | For a weighed location: its `confidence` (0–100), the `combination` used and the `weighers`. |
| `rules_used` | For a rule resolution: `RuleUse(rule, reference, source, target)`, where `reference` is the BoOrtho entry (`boortho/lexicons/archaic.tsv:6`) or particle rule it went by. |
| `rules_tried` | For a weighed location: `RuleTried(rule, reason, references)` for each rule that applied but could not choose, and why. |
| `review` | Whether a reviewer should look at this location first. |
| `difference_class` | The most substantive class among the readings. |

### `NoteReading`

| Field | Meaning |
| --- | --- |
| `text` | The reading (`""` for an omission, rendered `om.`). |
| `sigla` | The witnesses that have it. |
| `classes` | Its difference classes against the base reading, least substantive first (`()` for the base reading). |
| `chosen` | Whether it is the proposal. |
| `support` | Its share of the votes, 0–100: one vote per witness family, split among the family's members. |
| `score` | For a weighed location, a `ReadingScore`: `support`, `supporters`, `families`, each weigher's `WeigherScore(weigher, score, raw)` (`score` is `None` when the weigher abstained), `combined`, and `endorsements` (the readings ByT5 corrects into this one, when asked for; shown, not counted). |
| `difference_class` | Its most substantive class. |

## Resolution tags

| Tag | How the location was settled | Review |
| --- | --- | --- |
| `rule/punctuation_or_spacing_only` | A punctuation or formatting difference: the base witness's text, with the typographic conventions applied. | |
| `rule/shorthand_written_out` | The written-out form over an abbreviation (BoOrtho). | |
| `rule/modern_spelling` | The modern form over an archaic one (BoOrtho). | |
| `rule/preferred_spelling` | BoOrtho's target among variant spellings. | |
| `rule/correct_particle` | The only particle BoOrtho's particle rules accept in context. | |
| `rule/sanskrit_most_votes` | Among transliterations of the same Sanskrit, the reading with the most family votes. | |
| `weighed/clear_winner` | A clear lead in support (unless it is left out) and at least 60% confidence (`min_confidence`). | |
| `weighed/support_disputed` | The highest combined score, but another reading has at least as much support or at least as many witnesses. | yes |
| `weighed/low_confidence` | Under 60% confidence (`min_confidence`). | yes |
| `weighed/equal_scores` | Equal combined scores: the base witness's reading is kept. | yes |

A rule chooses only a reading some witness has, and only when every other reading is explained by the rule pointing to it. A rule beats support: a modern form in 1 witness beats an archaic form in 5. The note shows the support, so the reviewer can overrule it.

Weighing scores each reading as `support × mean(validity, kenlm, byt5) / 100`, leaving out a weigher that abstains or whose model is not given. A `Policy` changes how much each one counts, and the note's `combination` says how it was done:

- **support**: the reading's share of the family votes, 0–100.
- **validity**: 100 for well-formed syllables, falling to 70 when all are invalid; it abstains on an omission.
- **kenlm**: the reading's fluency in its segment. The best reading gets 100, and the others lose a factor of 10 per unit of log10 probability per syllable behind it. It abstains on an omission.
- **byt5**: how likely the spell checker is to leave the segment unchanged with the reading in place, scaled like KenLM but not per syllable. It abstains on an omission and on a segment it cannot read (over 380 bytes in Wylie, or not the same after conversion to Wylie and back).

Confidence is the chosen reading's share of the combined scores.

## Difference classes

From least to most substantive. A reading's classes are ranked in this order, and `TAXONOMY_VERSION` in `version.py` is bumped whenever the list or the order changes.

| Class group | Classes |
| --- | --- |
| surface | `whitespace_linebreak`, `graphical_unicode`, `mark_0f35`, `yig_mgo`, `punctuation`, `tsheg_merge_split` |
| ocr | `garbage_nontibetan`, `pa_ba`, `visual_ocr_confusion`, `abbreviation`, `variant_spelling`, `archaic`, `stacking`, `sanskrit` |
| syntax | `compound`, `case_marker/allomorph` |
| ocr | `homophone_strict`, `homophone`, `prefix` |
| syntax | `verb_form`, `verb_transitivity`, `case_marker/change` |
| structural | `reordering`, `insertion`, `deletion` |
| residual | `unfolded_1to1`, `divergent` |

`whitespace_linebreak` makes a formatting difference; the other surface classes make a punctuation difference.

## Typographic conventions

These are applied to the whole critical text:

- One tsheg and one shad: ༌ is ་, ༎ is །།
- A tsheg between ང and a shad: ང་།
- No other tsheg before a shad: ཀ།
- A space in a double shad: ། །

## Timing

`bocritic.timing.stopwatch()` times the stages of the runs inside it (`models`, `reading`, `classification`, `families`, `rules`, `weighing`, `validity`, `kenlm`, `byt5`, `edition`):

```python
from bocritic.timing import stopwatch

with stopwatch() as seconds:
    propose_edition(Collation.from_alignment(rows, texts, sigla))
print(seconds)
```

## Architecture decisions

- [0001](https://github.com/WeBuddhist/BoCritic/blob/main/docs/adr/0001-bocritic-owns-classification-and-proposals.md) BoCritic owns classification and proposals; pydurma-ui only stores and reviews
- [0002](https://github.com/WeBuddhist/BoCritic/blob/main/docs/adr/0002-boortho-is-the-only-lexicon-source.md) BoOrtho is the only source of orthography lexicons
- [0003](https://github.com/WeBuddhist/BoCritic/blob/main/docs/adr/0003-language-models-never-break-a-tie.md) Language models never break a tie (superseded by 0008)
- [0004](https://github.com/WeBuddhist/BoCritic/blob/main/docs/adr/0004-only-attested-readings-are-proposed.md) BoCritic only proposes readings some witness has
- [0005](https://github.com/WeBuddhist/BoCritic/blob/main/docs/adr/0005-read-pydurmas-matrix-without-importing-pydurma.md) Read Pydurma's token matrix without importing Pydurma
- [0006](https://github.com/WeBuddhist/BoCritic/blob/main/docs/adr/0006-one-standardised-edition-rules-outrank-support.md) One standardised edition, and orthography rules outrank witness support
- [0007](https://github.com/WeBuddhist/BoCritic/blob/main/docs/adr/0007-weigh-a-segment-left-to-right.md) Weigh the variant locations of a segment left to right
- [0008](https://github.com/WeBuddhist/BoCritic/blob/main/docs/adr/0008-weighing-always-decides.md) Weighing always decides, and says how sure it was
- [0009](https://github.com/WeBuddhist/BoCritic/blob/main/docs/adr/0009-one-collation-type-and-read-alignments-too.md) One collation type, and read alignments as well as Pydurma's matrix
- [0010](https://github.com/WeBuddhist/BoCritic/blob/main/docs/adr/0010-the-editor-sets-how-much-each-weigher-counts.md) The editor sets how much each weigher counts
- [0011](https://github.com/WeBuddhist/BoCritic/blob/main/docs/adr/0011-check-the-witnesses-before-collating.md) Check the witnesses before collating
- [0012](https://github.com/WeBuddhist/BoCritic/blob/main/docs/adr/0012-one-classifier-with-the-callers-scripts-and-lists.md) One classifier, with the caller's scripts and lists
- [0013](https://github.com/WeBuddhist/BoCritic/blob/main/docs/adr/0013-kenlm-ranks-homophones.md) KenLM ranks readings that sound the same
