# Reference

The package exports `propose_edition`, `classify_readings`, `CriticalEdition`, `Models`, `Scorer`, `SPELL_CHECKER`, `SpellCheckerUnavailable`, `CLASSES` (every difference class with its group, least substantive first) and `TAXONOMY_VERSION`. The terms used here are defined in the [glossary](https://github.com/WeBuddhist/BoCritic/blob/main/GLOSSARY.md).

## `propose_edition(matrix, texts, sigla, models=None) -> CriticalEdition`

| Parameter | Type | Meaning |
| --- | --- | --- |
| `matrix` | `Sequence[Sequence[Cell]]` | Pydurma's post-processed token matrix. One row per aligned position, one cell per witness: `(start, end, position_increment, normalized_string)` or `None` for a gap. Base witness in column 0. |
| `texts` | `Sequence[str]` | Each witness's original text, in column order. Readings are cut from these at `start:end`, never taken from the normalized strings. |
| `sigla` | `Sequence[str]` | Each witness's siglum, in column order. |
| `models` | `Models \| None` | The language models to weigh with. Without them, weighing runs on support and syllable validity. |

Raises `ValueError` when rows differ in width, when the numbers of texts, sigla and columns differ, or when a cell falls outside its witness's text.

## `classify_readings(base_text, locations) -> list[list[tuple[str, ...]]]`

The difference classes a run would give, without a run: for a caller that joins or splits locations, or rewrites readings, afterwards. Each location is `((start, end), readings)`: its span in the base witness's text and its readings, the base witness's first. The result has one list per location and one tuple of classes per reading, least substantive first (`()` for a reading that is the same as the base's).

Pass every location in one call: BoOrtho's lexicons are read again on each. Raises `ValueError` for a span outside the text or a location without readings.

## `Models`

| Field | Meaning |
| --- | --- |
| `kenlm` | A `Scorer`, or the path to a KenLM binary model, loaded memory-mapped. Needs the `models` extra. |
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
| `stamp` | A `VersionStamp`: the `bocritic` and `boortho` versions (with their Git commits when installed from Git), the `taxonomy` version and the `models` used. When it changes, a caller can offer a re-run. |
| `render()` | The critical text with `[n]` note markers, then the apparatus. Punctuation and formatting differences (`rule/punctuation_or_spacing_only`) are left out. |
| `to_dict()`, `to_json(**kwargs)` | The edition as plain data. Derived values (`review`, `difference_class`, `abstained`) are written out too. |
| `from_dict(data)`, `from_json(text)` | Read it back. |

### `Note`

| Field | Meaning |
| --- | --- |
| `rows` | The matrix rows the variant location covers. |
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
| `weighed/clear_winner` | A clear lead in support and at least 60% confidence. | |
| `weighed/support_disputed` | The highest combined score, but another reading has at least as much support or at least as many witnesses. | yes |
| `weighed/low_confidence` | Under 60% confidence. | yes |
| `weighed/equal_scores` | Equal combined scores: the base witness's reading is kept. | yes |

A rule chooses only a reading some witness has, and only when every other reading is explained by the rule pointing to it. A rule beats support: a modern form in 1 witness beats an archaic form in 5. The note shows the support, so the reviewer can overrule it.

Weighing scores each reading as `support × mean(validity, kenlm, byt5) / 100`, leaving out a weigher that abstains or whose model is not given:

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
    propose_edition(matrix, texts, sigla)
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
