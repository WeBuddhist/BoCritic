<h1 align="center">
  <br>
  <a href="https://openpecha.org"><img src="https://avatars.githubusercontent.com/u/82142807?s=400&u=19e108a15566f3a1449bafb03b8dd706a72aebcd&v=4" alt="OpenPecha" width="150"></a>
  <br>
</h1>

# BoCritic

BoCritic proposes a critical edition of a Tibetan text from a [Pydurma](https://github.com/buda-base/pydurma) collation. At every place where the witnesses disagree, it classifies the difference, proposes the edition's text, and says why, so that a human reviewer can accept or change it.

<p align="center">
  <a href="#what-it-does">What it does</a> •
  <a href="#who-this-project-is-for">Who it is for</a> •
  <a href="#install">Install</a> •
  <a href="#use">Use</a> •
  <a href="#development">Development</a> •
  <a href="#documentation">Documentation</a> •
  <a href="#how-to-get-help">Help</a> •
  <a href="#license">License</a>
</p>
<hr>

## What it does

Given Pydurma's aligned token matrix and the witnesses' original texts, base witness first, BoCritic:

1. **Finds every variant location**, the stretches where at least one witness differs, and groups the witnesses that share a reading.
2. **Classifies each reading** against the base witness's reading, from one closed, ranked taxonomy: punctuation and formatting, OCR and scribal errors, abbreviations, archaic forms, variant spellings, homophones, particle allomorphs, case marker changes, Sanskrit transliterations, insertions, deletions and more. The orthography lexicons come from [BoOrtho](https://github.com/WeBuddhist/BoOrtho), and Sanskrit is spotted with [botok](https://github.com/OpenPecha/botok).
3. **Groups the witnesses into families**: witnesses that agree so often that they are copies of one exemplar, and so count as one vote.
4. **Resolves by rule** where an orthography rule prefers one of the readings some witness has: the written-out form over an abbreviation, the modern form over an archaic one, BoOrtho's spelling among variant spellings, the only particle that BoOrtho's particle rules accept in context, and the family majority among Sanskrit transliterations. Punctuation and formatting follow the edition's typographic conventions.
5. **Weighs every other location**: the reading with the highest combined score of family support × syllable validity (and fluency in context, by KenLM, the ByT5 spell checker or both, when they are given) is proposed. Weighing always decides, and its tag says how sure it was, so the doubtful cases can be reviewed first.
6. **Returns a `CriticalEdition`**: the base text with every proposal applied, and a note at each variant location with all the readings, their witnesses and classes, the resolution tag, the rule or score breakdown behind it, and a version stamp. It renders as plain text with an apparatus, or round-trips through JSON.

BoCritic only ever proposes a reading that some witness has; an editor's own reading is the reviewer's call. Collation is Pydurma's job, and storing and reviewing decisions is pydurma-ui's.

## Who this project is for

Editors and developers producing critical editions of Tibetan texts from several witnesses (block prints, manuscripts, e-texts, OCR), who want a complete machine proposal with its reasons to review, rather than an alignment to work through by hand. In particular, it is the classification and proposal engine behind pydurma-ui's review app.

## Install

BoCritic needs Python 3.11 or later. It installs BoOrtho and bophono from pinned Git commits, so Git must be available. The first run needs a network connection: botok downloads its dictionary from GitHub, once.

```bash
pip install "bocritic @ git+https://github.com/WeBuddhist/BoCritic.git"
```

To weigh with language models too (KenLM, the ByT5 spell checker or both), install the `models` extra:

```bash
pip install "bocritic[models] @ git+https://github.com/WeBuddhist/BoCritic.git"
```

Each model is optional; without any, weighing runs on support and syllable validity alone.

- **KenLM** needs a binary model of Tibetan syllables, such as pydurma-ui's `BoKenlm-syl-wholeskt.q8.binary`.
- **ByT5** is BDRC's spell checker, `BDRC/Bo-Spell-Checker` on Hugging Face. BoCritic downloads it, loads a local copy, or calls it as a service by URL (which needs no `models` extra, but sends the segments being weighed to that service). The service's token, if it needs one, goes in `BOCRITIC_BYT5_TOKEN`. If the service cannot be reached after three tries, or refuses a request (a wrong token), the run raises `SpellCheckerUnavailable`, and you can run again without ByT5.

## Use

```python
from bocritic import SPELL_CHECKER, Collation, Models, Policy, Weights, check_witnesses, propose_edition

# texts:  each witness's original text, base witness first
# sigla:  each witness's siglum, in the same order
check_witnesses(texts, sigla).suspects   # before collating: files that look like a different text

# rows:   the alignment, one row per aligned position and one (start, end) cell, or None, per witness
collation = Collation.from_alignment(rows, texts, sigla)
# or, from Pydurma's post-processed matrix, with coarser variant locations:
collation = Collation.from_matrix(matrix, texts, sigla)

edition = propose_edition(collation)

# or, with language models (either or both), counting the witnesses' votes for less:
models = Models(kenlm="BoKenlm-syl-wholeskt.q8.binary", byt5=SPELL_CHECKER)
edition = propose_edition(collation, models, Policy(Weights(support=0.5)))

print(edition.render())             # the critical text with note markers, then the apparatus
for note in edition.notes:
    if note.review:                 # weighed on a tie or with low confidence: look here first
        print(note.tag.value, [(r.text, r.sigla) for r in note.readings])

data = edition.to_json()            # and CriticalEdition.from_json(data) reads it back
```

For three witnesses where B alone has ཅ་ for ཁ་, `edition.render()` gives:

```text
ཀ་ཁ་[1]ག།

[1] ཁ་] A C; ཅ་ B (weighed/clear_winner, 67%)
    ཁ་ support 67 × validity 100 = 67; ཅ་ support 33 × validity 100 = 33
```

To classify the readings without proposing an edition, use `classify_collation(collation)`. For locations changed after a run, for example when a reviewer joins two, use `classify_readings` with the base witness's text and every location's span and readings, the base witness's first:

```python
from bocritic import classify_readings

classify_readings("ཀ་ཁ་ག།", [((2, 4), ["ཁ་", "ཅ་"])])
# [[Difference(classes=()), Difference(classes=('unfolded_1to1',))]], shortened: each reading's, empty for the base's
```

See [Getting started](docs/getting-started.md) for producing the matrix with Pydurma, and the [Reference](docs/reference.md) for every field of the result.

## Development

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
PYTHONPATH=src pytest
```

- The tests run BoCritic on three demo collations from pydurma-ui (`tests/data/demos`) and compare the counts by resolution tag and difference class with golden summaries. After a deliberate change to the results, regenerate them with `BOCRITIC_UPDATE_GOLDEN=1 PYTHONPATH=src pytest tests/test_demos.py` and review the diff.
- The tests need no network and no real model: KenLM, the ByT5 spell checker and its service are fakes, and botok's dictionary comes from a copy in `tests/data/botok` (see `tests/conftest.py`).
- The volume benchmark (a 6-witness, 1M-character volume in under 10 minutes on CPU) is opt-in: `BOCRITIC_BENCHMARK=1 PYTHONPATH=src pytest tests/test_volume_benchmark.py`.
- The demo matrices and alignments are rebuilt with Pydurma, which only the script depends on: `uv run scripts/collate_demos.py`.
- CI checks formatting with black and isort (120 columns), lints with flake8, type-checks with mypy, and runs the tests.
- Changing the difference classes or their ranking means bumping `TAXONOMY_VERSION` in `src/bocritic/version.py`.

## Documentation

- [Getting started](docs/getting-started.md): install, collate, propose, read the result.
- [Reference](docs/reference.md): the API, the resolution tags, the difference classes and the result's fields.
- [How it works](docs/background.md): the pipeline step by step.
- [Examples](docs/examples.md): the demo collations and what BoCritic makes of them.
- [Glossary](GLOSSARY.md): the project's terms, used the same way in the code and the docs.
- [Architecture decisions](docs/adr/): why BoCritic works as it does.

## How to get help

- File an [issue](https://github.com/WeBuddhist/BoCritic/issues).
- Email us at openpecha[at]gmail.com.
- Join our [Discord](https://discord.com/invite/7GFpPFSTeA).

## License

BoCritic is licensed under the [MIT License](LICENSE).
