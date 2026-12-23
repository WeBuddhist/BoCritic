"""Plain rendering: the critical text with numbered note markers, then the notes."""

from __future__ import annotations

from .result import CriticalEdition, Note, NoteReading, ReadingScore, ResolutionTag, RuleTried, RuleUse

OMISSION = "om."
ABSTAINED = "–"


def render_plain(edition: CriticalEdition) -> str:
    """The apparatus leaves out punctuation and formatting differences (``rule/punctuation_or_spacing_only``)."""
    shown = [note for note in edition.notes if note.tag != ResolutionTag.RULE_PUNCTUATION_OR_SPACING_ONLY]
    text = edition.text
    for number, note in reversed(list(enumerate(shown, 1))):
        text = f"{text[: note.end]}[{number}]{text[note.end :]}"
    lines = [text, ""]
    for number, note in enumerate(shown, 1):
        lines.append(f"[{number}] {_apparatus(note)} ({_status(note)})")
        if any(r.score for r in note.readings):
            lines.append("    " + "; ".join(_breakdown(r) for r in _lemma_first(note) if r.score))
            lines.extend(f"    {_endorsed(r)}" for r in _lemma_first(note) if r.score and r.score.endorsements)
        if note.rules_used:
            support = ", ".join(f"{_text(r)} {r.support:.0f}" for r in _lemma_first(note) if r.support is not None)
            lines.append(f"    {'; '.join(_used(u) for u in note.rules_used)}; support {support}")
        lines.extend(f"    {_tried(t)}" for t in note.rules_tried)
    return "\n".join(lines) + "\n"


def _lemma_first(note: Note) -> list[NoteReading]:
    return sorted(note.readings, key=lambda r: not r.chosen)


def _apparatus(note: Note) -> str:
    lemma, *others = _lemma_first(note)
    rest = "; ".join(f"{_text(r)} {' '.join(r.sigla)}" for r in others)
    return f"{_text(lemma)}] {' '.join(lemma.sigla)}; {rest}"


def _status(note: Note) -> str:
    parts = [note.tag.value]
    if note.weighing:
        parts.append(f"{note.weighing.confidence:.0f}%")
    if note.review:
        parts.append("review")
    return ", ".join(parts)


def _breakdown(reading: NoteReading) -> str:
    score: ReadingScore = reading.score  # type: ignore[assignment]
    factors = [f"support {score.support:.0f}"]
    factors += [f"{w.weigher} {ABSTAINED if w.score is None else f'{w.score:.0f}'}" for w in score.weights]
    return f"{_text(reading)} {' × '.join(factors)} = {score.combined:.0f}"


def _endorsed(reading: NoteReading) -> str:
    score: ReadingScore = reading.score  # type: ignore[assignment]
    sources = ", ".join(e or OMISSION for e in score.endorsements)
    return f"byt5 corrects {sources} → {_text(reading)}"


def _used(use: RuleUse) -> str:
    return f"{use.rule} {use.reference} {use.source} → {use.target}"


def _tried(tried: RuleTried) -> str:
    references = f" ({', '.join(tried.references)})" if tried.references else ""
    return f"{tried.rule} tried: {tried.reason}{references}"


def _text(reading: NoteReading) -> str:
    return reading.text or OMISSION
