# Weigh the variant locations of a segment left to right

When several variant locations in one segment reach weighing, KenLM judges them in text order, not all against the base text. The first is scored with the segment's text from its start up to the next weighed location. Each later one is scored with its left context as already settled (the readings proposed for the locations before it) and its right context up to the next weighed location, or to the end of the segment for the last one. Rule resolutions are applied to the whole segment before weighing starts, so they count on both sides. Punctuation and formatting differences use the base witness's text. Scoring each location against its neighbours' base readings would judge it next to text the edition may not keep. Cutting the right context at the next unsettled location keeps a reading from being judged against a neighbour that may still change.

Updated 2026-12-22: the ByT5 spell checker is back (dropped on 2026-12-18): when it is given, it judges each location in the same context as KenLM.

## Example

On zla-od-gzhon-nu, two locations of one segment reach weighing:

> །**[ཡེངས་པ་ / ཡེངས་བ་ / གཡེང་བ་]** མེད་པར་ **[སྒྲུབ་ / བསྒྲུབ་]** ལ་ནན་ཏན་མཛད།

1. The first is scored on །… མེད་པར་, stopping before the second. KenLM gives གཡེང་བ་ 100, ཡེངས་པ་ 80 and ཡེངས་བ་ 48. Support is equal, so གཡེང་བ་ is proposed.
2. The second is scored on །གཡེང་བ་མེད་པར་ … ལ་ནན་ཏན་མཛད།, with the first as just settled. སྒྲུབ་ is proposed.

Updated 2026-12-28: we measured what this order changes, with KenLM, on the demos' 1,033 weighed locations (read from an alignment):

| Instead | Proposals that change |
| --- | ---: |
| Right context to the end of the segment, in the base's text | 1 |
| The base's text on both sides | 2 |
| No context at all | 46 |

So context matters, but the order hardly does: most segments have one weighed location at most, and KenLM only looks a few syllables away. The one change on the first row is the example above. With སྒྲུབ་ in view, KenLM prefers ཡེངས་པ་ (100, against 34 for གཡེང་བ་), and five of the six witnesses do have སྒྲུབ་ there: the cut can also hide useful text. The decision stands because it avoids judging a reading next to text the edition drops, not because it changes much.
