"""BoCritic: a proposed critical edition of a Tibetan text from a Pydurma collation."""

from .propose import propose_edition
from .result import CriticalEdition

__all__ = ["propose_edition", "CriticalEdition"]
