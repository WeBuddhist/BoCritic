# Examples

## A minimal collation

Three witnesses, where B alone has ཅ་ for ཁ་:

```python
from bocritic import Collation, propose_edition

texts = ["ཀ་ཁ་ག།", "ཀ་ཅ་ག།", "ཀ་ཁ་ག།"]
matrix = [
    [(0, 2, 1, "ཀ་"), (0, 2, 1, "ཀ་"), (0, 2, 1, "ཀ་")],
    [(2, 4, 1, "ཁ་"), (2, 4, 1, "ཅ་"), (2, 4, 1, "ཁ་")],
    [(4, 6, 1, "ག།"), (4, 6, 1, "ག།"), (4, 6, 1, "ག།")],
]
edition = propose_edition(Collation.from_matrix(matrix, texts, ["A", "B", "C"]))
print(edition.render())
```

```text
ཀ་ཁ་[1]ག།

[1] ཁ་] A C; ཅ་ B (weighed/clear_winner, 67%)
    ཁ་ support 67 × validity 100 = 67; ཅ་ support 33 × validity 100 = 33
```

No rule applies, so the location is weighed: ཁ་ has two of the three family votes, both readings are valid syllables, and ཁ་ wins with 67% confidence.

## The demo collations

The tests run BoCritic, without a language model, on three of pydurma-ui's demos (`tests/data/demos`). Their source is BDRC's normalized editions. Each has six witnesses, base first:

| Demo | Text | Witnesses |
| --- | --- | --- |
| `tilo-naro` | Life of Tilopa and Naropa (sgam po pa): narrative prose, 14k characters | X1, Mod1, Wb1, Mod2, Wb2, Wb3 |
| `zla-od-gzhon-nu` | Verse prayer-biography of Gampopa (phag mo gru pa): verse, 5k characters | T1, Mod1, T2, Mod2, Ms1, Mod3 |
| `zab-mo-nang-don` | The Profound Inner Meaning (karma pa rang byung rdo rje): doctrinal treatise, 54k characters | X1, Wb1, Wb2, X2, T1, X3 |

What BoCritic makes of them, from the golden summaries (`summary.json`):

| | tilo-naro | zla-od-gzhon-nu | zab-mo-nang-don |
| --- | ---: | ---: | ---: |
| Variant locations | 661 | 312 | 3,165 |
| Witness families | 4 | 3 | 3 |
| `rule/punctuation_or_spacing_only` | 357 | 223 | 2,539 |
| `rule/preferred_spelling` | | | 5 |
| `rule/correct_particle` | 1 | | 6 |
| `rule/sanskrit_most_votes` | 21 | 1 | 10 |
| `weighed/clear_winner` | 180 | 24 | 297 |
| `weighed/support_disputed` (review) | 18 | 20 | 8 |
| `weighed/low_confidence` (review) | 61 | 35 | 252 |
| `weighed/equal_scores` (review) | 23 | 9 | 48 |

Most variant locations are punctuation and formatting. Of the rest, a reviewer is pointed first to the tied and low-confidence weighings.

To see one in full:

```python
import gzip, json
from pathlib import Path
from bocritic import Collation, propose_edition

folder = Path("tests/data/demos/tilo-naro")
witnesses = json.loads((folder / "demo.json").read_text())["witnesses"]
texts = [(folder / w["file"]).read_bytes().decode("utf-8") for w in witnesses]  # keep line ends as collated
matrix = json.loads(gzip.decompress((folder / "matrix.json.gz").read_bytes()))["matrix"]

edition = propose_edition(Collation.from_matrix(matrix, texts, [w["siglum"] for w in witnesses]))
print(edition.render())
```
