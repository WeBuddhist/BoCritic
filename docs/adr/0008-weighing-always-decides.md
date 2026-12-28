# Weighing always decides, and says how sure it was

Supersedes ADR 0003.

Every variant location that no rule resolves gets a proposal: the reading with the highest combined score of support, syllable validity and KenLM. A tie in support is broken by syllable validity and KenLM, and a low confidence no longer leaves the location undecided. If the combined scores are exactly equal, the base witness's reading is kept. The note gives the full score breakdown, and the resolution tag says how sure the weighing was:
- `weighed/clear_winner`: a clear lead in support and at least 60% of the scores;
- `weighed/support_disputed`: another reading has at least as much support or at least as many witnesses;
- `weighed/low_confidence`: under 60%;
- `weighed/equal_scores`: equal scores, base reading kept.

We chose a complete machine edition over leaving locations open. pydurma-ui's expert review found that model tie-breaks were wrong 3 times out of 16, mostly on 3:3 splits between two traditions. So those cases are not hidden: they carry their own tags and a review flag, and the reviewer can go straight to them.

Updated 2026-12-22: the ByT5 spell checker is back in the combined score (dropped on 2026-12-18), counted like KenLM when its model or service is given; it only scores unless endorsements are asked for. On the three demos it changed 21 proposals: 11 more right, 4 more wrong and 6 right ones lost.

Updated 2026-12-23: the tags were renamed to say what was chosen (`weighed` is now `weighed/clear_winner`, `weighed/support_tie` is `weighed/support_disputed` and `weighed/exact_tie` is `weighed/equal_scores`). Results saved with the former names still load.

## Examples

One location for each tag, from the demos with KenLM. A score is support × the mean of validity and KenLM; validity is 100 everywhere here.

| Tag | Readings: support, KenLM → score | Confidence |
| --- | --- | ---: |
| `weighed/clear_winner` | **གདམས་** 75, 100 → 75; གདམ་ 25, 6 → 13 | 85% |
| `weighed/support_disputed` | སྡུད་ 50, 7 → 27; **བསྡུད་** 50, 100 → 50 | 65% |
| `weighed/low_confidence` | **ཅིག་བརྡབས་** 50, 4 → 26; གཅིག་བརྡབས་ 25, 100 → 25; ཅིག་བསྡབས་ 25, 0 → 13 | 41% |
| `weighed/equal_scores` | **བ་ལང་གི་མཆོག་སྦྱིན་ཅན་** 50, 100 → 50; omitted 50, not judged → 50 | 50% |

Support counts families, not witnesses. In the last row two witnesses have the phrase and four omit it, but each side is two families, so the base's reading is kept.

With KenLM, 244 of the demos' 1,033 weighed locations are flagged for review (read from an alignment).
