# KenLM ranks readings that sound the same

Extends ADR 0008 and ADR 0010.

Many variants are homophones: བསྟན and བརྟན are pronounced alike, and a scribe who writes by ear can put either. How many witnesses have one of them says little about which is right, because the same mistake is easily made twice. The context says more, and that is what a language model reads.

So where every reading is a homophone of the base's (`homophone_strict` or `homophone`) and KenLM scored them all, the location has its own weights, `Policy.homophones`:

| | `support` | `validity` | `kenlm` | `byt5` |
| --- | ---: | ---: | ---: | ---: |
| `Weights()`, everywhere else | 1 | 1 | 1 | 1 |
| `KENLM_RANKS`, between homophones | 0.5 | 0 | 1 | 0 |

KenLM ranks the readings, and the witnesses count where it hesitates: with a quarter of the votes against three quarters, a reading wins if KenLM finds it more than 1.7 times as fluent per syllable. Validity is left out because it is 100 for nearly every homophone, and would only soften KenLM's judgement.

- Two forms of a verb (སྒྲུབ / བསྒྲུབ, classes `verb_form` and `verb_transitivity`) are left out although they often sound the same: there the choice is one of tense or meaning, not of spelling. Forms missing from our verb lists still get through, such as སྡུད / བསྡུད.
- Look-alike letters are allowed. A location where a reading also adds a syllable, or has another particle, is weighed as before.
- Only attested readings are proposed, as everywhere (ADR 0004).
- A proposal against the majority is tagged `weighed/support_disputed`, so it is flagged for review.
- Without KenLM nothing changes. `Policy(homophones=None)` switches it off.

## What we know, and what we don't

The KenLM model (`BDRC/BoKenlm-syl-heldout`) was tested on 48 texts it was not trained on. Hiding one syllable and choosing among the spellings of exactly the same sound, it finds the right one 97.5% of the time in passages that are new to it.

On the demos' variants we can only compare with the majority of the witnesses. KenLM prefers the majority's reading this often:

| | Sounds exactly the same | Sounds nearly the same |
| --- | ---: | ---: |
| tilo-naro | 63% of 106 pairs | 76% of 37 |
| zab-mo-nang-don | 81% of 140 | 86% of 160 |
| zla-od-gzhon-nu | 80% of 15 | 67% of 15 |

These pairs include verb forms. Only tilo-naro is a fair test: the other two texts are largely in BoCorpus, so KenLM has read an edition of them. A larger neural model did no better (62% and 81% on tilo-naro) and needs far more computation, so BoCritic does not use it.

**This does not show that KenLM is right where it disagrees with the majority.** That needs texts whose variants an editor has settled, and we have none yet. We chose to go ahead without them because every such proposal is flagged. The first edited text should be used to check this decision, and the numbers in `KENLM_RANKS`.

## Example

On tilo-naro, Wb3 has བཟའ་བར་འཕངས་ནས་ and the other five witnesses བཟའ་བར་ཕངས་ནས་. By families that is 25 to 75, and KenLM gives them 100 and 14:

| | འཕངས་ | ཕངས་ | Proposed |
| --- | ---: | ---: | --- |
| as before | 25 × 100 = 25 | 75 × 57 = 43 | ཕངས་ |
| with `KENLM_RANKS` | 50 × 100 = 50 | 87 × 14 = 12 | འཕངས་, `weighed/support_disputed` |

On the three demos with KenLM (read from an alignment), 149 of the 1,032 weighed locations have only homophones. The proposal changes at 19 of them, each time to a reading with fewer votes, and 257 locations are flagged for review instead of 239. Among the changes are གཅིག་བརྡབས་ for ཅིག་བརྡབས་, དྭགས་ལྷ་ for དྭགས་ལ་ and དངོས་གྲུབ་བརྙེས་ for དངོས་གྲུབ་མཉེས་.
