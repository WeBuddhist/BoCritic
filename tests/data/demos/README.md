# Demo collations

The three demos of pydurma-ui (`pydurma_ui/demo/`, commit 9fcac71, 2026-12-09), copied unchanged:
`demos.json` and, per demo, `demo.json` (title, source bundle, witnesses in order, base first, with
their BDRC ids) and one text file per witness. Their source is BDRC's normalized editions, sample
`tuning100-20261127` (see each `demo.json`).

`matrix.json.gz` in each demo is Pydurma's post-processed token matrix for the witnesses, and
`alignment.json.gz` the same alignment before Pydurma merges its rows, both made by
`scripts/collate_demos.py` with buda-base Pydurma at the commit pydurma-ui pins. Rebuild it only
when the texts or the Pydurma pin change:

    uv run scripts/collate_demos.py

`summary.json` is the golden summary of BoCritic's result on the demo (see `tests/test_demos.py`).
After a deliberate change to the results, regenerate it and review the diff:

    BOCRITIC_UPDATE_GOLDEN=1 PYTHONPATH=src pytest tests/test_demos.py
