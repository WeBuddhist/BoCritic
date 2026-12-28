# Read Pydurma's token matrix without importing Pydurma

BoCritic's input is the post-processed token matrix of buda-base Pydurma (one row per aligned position, one `(start, end, position_increment, normalized_string)` cell or `None` per witness, consecutive differing rows already merged) together with each witness's original text and siglum, the base witness in column 0. BoCritic reads that shape as plain lists and does not depend on the Pydurma package: Pydurma is narrowing to collation, so the KenLM scoring BoCritic needs is copied in and adapted from Pydurma's `KenlmTokenWeigher` rather than imported. Readings are cut from the original texts at `start:end`, because the normalized strings have already erased the differences BoCritic classifies.

## Example

Three witnesses, the second with a line break and another particle:

```python
texts = ["རོལ་ཏུ་གནས", "རོལ་\nདུ་གནས", "རོལ་དུ་གནས"]
matrix = [
    [(0, 7, 1, "རོལ་ཏུ་"), (0, 8, 1, "རོལ་\nདུ་"), (0, 7, 1, "རོལ་དུ་")],  # differs: a variant location
    [(7, 10, 1, "གནས"), (8, 11, 1, "གནས"), (7, 10, 1, "གནས")],
]
```

BoCritic uses only each cell's `start` and `end`, and reads `texts[1][0:8]`.

Updated 2026-12-28:

- The matrix is no longer the only input: BoCritic also reads the alignment it is made from (ADR 0009).
- The reason given above for not using the normalized strings was wrong. Pydurma erases differences in the codes it aligns on, not in the string it leaves in a cell, which is nearly the original: they differ in 1 of the demos' 108,960 cells, where a stray vowel sign was dropped (ུ་གསོལ → ་གསོལ). Cutting from the original texts is still right: it keeps such characters, and gives each reading its place in its witness.
