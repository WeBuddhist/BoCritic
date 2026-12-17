"""What the KenLM and ByT5 weighing tests share: how their fake models read a text, and a
reading's raw model value."""


def syllables(text):
    """The syllables a fake model scores, tsheg and shad set aside."""
    return [s for s in text.replace("།", "་").split("་") if s]


def raw(score, weigher):
    """A reading's raw value from ``weigher`` (a fit or a fluency, log10), before scaling."""
    return next(w.raw for w in score.weights if w.weigher == weigher)
