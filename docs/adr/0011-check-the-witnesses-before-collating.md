# Check the witnesses before collating

Users sometimes add the wrong file to a collation. `check_witnesses` finds it from the texts alone, so an application can warn before it runs a collation that would make nearly every row a variant location.

Two texts are compared by their sequences of three syllables: how many they share, times the share of those that are in place, about as far in both texts from another shared sequence at least 20 syllables away. Both parts are needed. Two different texts share more by chance the longer they are, and a very noisy witness shares little, so the number shared cannot tell them apart; their order can.

Measured on pydurma-ui's demos and local projects:

| Compared | Shared, any order | Shared, in place |
| --- | --- | --- |
| Versions of one text (42 to 258,000 syllables) | 76% or more | 72% or more |
| The same, half of one version's syllables damaged | about 12% | 6 to 11% |
| Unrelated passages of one large volume, 3,000 to 150,000 characters | up to 14% | up to 5.1% |
| A short text and an unrelated large volume | up to 23% | up to 0.2% |

Two witnesses sharing 6% or more in place, in either direction, have a text in common. The largest group is the text. A witness outside it is `different_text`, one that covers less than half of what the others cover is `part_of_text`, and the reverse is `contains_more`. When no group is the largest, as with two files that don't match, the witnesses are `unclear`: something is wrong, but not which file.

The check never removes a witness; the application shows it and the user decides. A witness with over half its syllables wrong may be taken for a different text, which is worth a look too.

## Examples

`check_witnesses` on three witnesses of tilo-naro, with zla-od-gzhon-nu added by mistake and a fourth witness cut to its first quarter:

| Witness | Its sequences the others have | Theirs that it has | Match |
| --- | ---: | ---: | --- |
| X1 | 90% | 91% | `same_text` |
| Mod1 | 89% | 91% | `same_text` |
| Wb1 | 88% | 89% | `same_text` |
| the wrong file | 0.2% | 0.1% | `different_text` |
| the cut file | 91% | 24% | `part_of_text` |

With only X1 and the wrong file, both are `unclear`: nothing says which of the two is wrong.

A witness with fewer than 20 different sequences, about 22 syllables, is `too_short` to tell.
