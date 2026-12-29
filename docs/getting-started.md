# Getting started

BoCritic is a Python library. Its main entry point is `propose_edition`: you give it a Pydurma collation of your witnesses and get back a proposed critical edition. `classify_collation` gives the difference classes alone, without a run (see the [Reference](reference.md)).

## 1. Prerequisites

- Python 3.11 or later.
- Git, to install BoOrtho and bophono, which BoCritic pins to Git commits.
- Optionally, a KenLM binary model of Tibetan syllables (`BDRC/BoKenlm-syl-heldout` on Hugging Face, or your own), to weigh readings by fluency in context.
- Optionally, the ByT5 spell checker (`BDRC/Bo-Spell-Checker` on Hugging Face), which also weighs readings by fluency in context: downloaded, loaded from a local copy, or called as a service.
- To collate your own witnesses: [Pydurma](https://github.com/buda-base/pydurma). BoCritic does not depend on it.

## 2. Installation

```bash
pip install "bocritic @ git+https://github.com/WeBuddhist/BoCritic.git"
```

With KenLM and ByT5 support:

```bash
pip install "bocritic[models] @ git+https://github.com/WeBuddhist/BoCritic.git"
```

## 3. Collate the witnesses

BoCritic reads Pydurma's post-processed token matrix: one row per aligned position, and per witness one cell `(start, end, position_increment, normalized_string)`, or `None` where the witness has nothing. `start:end` indexes that witness's original text. The base witness is column 0.

This is how `scripts/collate_demos.py` collates, as pydurma-ui does:

```python
from pydurma.aligners.fdmp import FDMPaligner
from pydurma.bo.normalizer_bo import TibetanNormalizer
from pydurma.bo.tokenizer_bo import TibetanTokenizer
from pydurma.encoder import Encoder

def collate(texts: list[str]) -> list:
    tokenizer = TibetanTokenizer(Encoder(), TibetanNormalizer())  # one encoder for every witness
    strings, token_lists = [], []
    for text in texts:  # the raw text, so that the cells' offsets index exactly this string
        string, tokens = tokenizer.tokenize(text)
        strings.append(string)
        token_lists.append(tokens)
    FDMPaligner.assert_loop = staticmethod(lambda *args: None)  # as pydurma-ui: quadratic otherwise
    return FDMPaligner().get_alignment_matrix(strings, token_lists)
```

## 4. Propose the edition

```python
from bocritic import LANGUAGE_MODEL, SPELL_CHECKER, Collation, Models, propose_edition

texts = [base_text, other_text, third_text]   # the original texts, base witness first
sigla = ["D", "P", "N"]
matrix = collate(texts)

edition = propose_edition(Collation.from_matrix(matrix, texts, sigla))
# or, with KenLM:
edition = propose_edition(Collation.from_matrix(matrix, texts, sigla), Models(kenlm=LANGUAGE_MODEL))  # or a file
# or, with the ByT5 spell checker, alone or next to KenLM:
edition = propose_edition(Collation.from_matrix(matrix, texts, sigla), Models(byt5=SPELL_CHECKER))
```

`propose_edition` checks that the matrix, texts and sigla match and raises a `ValueError` that names the row and witness when they don't.

## 5. Read the result

```python
print(edition.render())       # the critical text with [n] note markers, then the apparatus

for note in edition.notes:
    if note.review:           # weighed on a tie or with low confidence
        print(note.tag.value, note.difference_class, [(r.text, r.sigla, r.chosen) for r in note.readings])

open("edition.json", "w").write(edition.to_json(indent=2))
```

The rendered apparatus leaves out punctuation and formatting differences, though every variant location keeps its note in `edition.notes`. For three witnesses where B alone has ཅ་ for ཁ་:

```text
ཀ་ཁ་[1]ག།

[1] ཁ་] A C; ཅ་ B (weighed/clear_winner, 67%)
    ཁ་ support 67 × validity 100 = 67; ཅ་ support 33 × validity 100 = 33
```

The first line of a note gives the proposed reading (the lemma) and its witnesses, then the other readings, then the resolution tag, the confidence and `review` when the location should be looked at first. The indented lines give the score breakdown of a weighed location, the rule and BoOrtho entry behind a rule resolution, or the rules that applied but could not choose.

See the [Reference](reference.md) for every field.

## 6. Troubleshooting

| Issue | Solution |
| --- | --- |
| `ImportError: KenLM is not installed` | Install the `models` extra: `pip install "bocritic[models] @ git+https://github.com/WeBuddhist/BoCritic.git"`. |
| `ImportError: The ByT5 spell checker needs CTranslate2 and pyewts` | Install the `models` extra, as above, or give `byt5` the URL of the spell checker service. |
| `ValueError: row N has … cells` or `… sigla for … witness columns` | Every matrix row needs one cell per witness, and there must be one text and one siglum per column. |
| `ValueError: row N, witness X: cell … is outside its text` | The cells must index the original texts you pass. Collate the exact strings you give BoCritic, not normalized copies. |

Get more help [here](help.md).
