"""Build hand-made collated editions for tests.

A collation is given row by row: each row is one string per witness (``None``
for a gap), base witness first. The texts are the rows joined per witness, and
each cell indexes its witness's text, as Pydurma's post-processed matrix does.
"""


def collation(*rows):
    width = len(rows[0])
    texts = [""] * width
    matrix = []
    for row in rows:
        cells = []
        for column, token in enumerate(row):
            if token is None:
                cells.append(None)
                continue
            start = len(texts[column])
            texts[column] += token
            cells.append((start, len(texts[column]), 1, token))
        matrix.append(cells)
    return matrix, texts
