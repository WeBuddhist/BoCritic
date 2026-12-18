"""BoCritic: a proposed critical edition of a Tibetan text from a Pydurma collation."""

from .propose import propose_edition
from .result import CriticalEdition
from .scoring import Models, Scorer

__all__ = ["propose_edition", "CriticalEdition", "Models", "Scorer"]
