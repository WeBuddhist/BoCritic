# One classifier, with the caller's scripts and lists

Extends ADR 0002.

pydurma-ui and BoCritic each had a copy of the same classifier, and they had drifted apart: BoCritic's knew BoOrtho's lexicons and Sanskrit, pydurma-ui's knew scripts, compounds across neighbouring locations and longer readings. On the three demos 103 of 9,950 readings were classed differently. BoCritic's now does all of it, so that pydurma-ui can drop its own.

- **Scripts.** A `Collation` has a script for each witness (`uchen`, the default, or `ume`), because the letters that look alike and the contractions scribes use differ between them.
- **The caller's lists.** BoCritic still copies no word list. A caller that has abbreviations or compounds BoOrtho lacks can pass them as `WordLists`. They only say how two readings differ: the rules go by BoOrtho's entries alone, so a caller's list never settles a location. When BoOrtho has the entries, the caller drops its list and nothing else changes.
- **Compounds across locations.** An alignment has the syllables a compound drops as separate additions (པར and པ in རྣམ་པར་ཐར་པ for རྣམ་ཐར), so the witnesses are compared over runs of neighbouring locations.
- **Longer readings.** Readings are compared letter by letter up to 5,000 characters, no longer up to 8 syllables. Above 8 syllables, a page header or one added word made the whole reading `divergent`. BoOrtho is still not asked about readings over 8 syllables, which are passages.
- **`Difference`.** A reading's classes come with what a reviewer is shown next to them: which form of an abbreviation or a stacking it has, and whether only one of the two readings is well formed.

The well-formedness flag needs to know which form of a particle goes after a letter, which ADR 0002 leaves to BoOrtho. We kept pydurma-ui's small table for the flag alone. BoOrtho's rules read a whole sentence and take about 0.3 s per reading, and don't cover པ/བ or ཅིང/ཞིང in the examples we tried. The table never gives a class or settles a location: `rule/correct_particle` still goes by BoOrtho.

On the demos, no proposal and no resolution tag changed. 73 readings are still classed differently from pydurma-ui, all of them Sanskrit or variant spellings that pydurma-ui did not know.

## Examples

| | Readings | Class |
| --- | --- | --- |
| Script | རྒྱས་ / དྱས་, both witnesses Uchen | `unfolded_1to1` |
| | the same, both Ume, where རྒྱ and དྱ look alike | `visual_ocr_confusion` |
| Caller's lists | གསུམ་ / གསུཾ་, no list | `unfolded_1to1` |
| | the same, with pydurma-ui's shorthands | `abbreviation`, contracted |
| Across locations | པར་ / nothing, then པ་ / nothing, in རྣམ་པར་ཐར་པ་ / རྣམ་ཐར་ | `compound` for both |
| Flag | འབྲེལ་བ་ / འབྲེལ་པ་ (after ལ it is བ) | `case_marker/allomorph`, only one well formed |

The lists only reach `classify_collation` and `classify_readings`. `propose_edition` takes none, so གསུམ་ / གསུཾ་ is weighed whatever the caller knows.
