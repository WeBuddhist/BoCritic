# BoCritic owns classification and proposals; pydurma-ui only stores and reviews

pydurma-ui grew its own difference classifier, reading weigher, witness families and proposers, and its DESIGN.md says pydurma should own them. We decided instead that BoCritic is their home: pydurma-ui's backend will call BoCritic and keep only storage, review and export, and Pydurma narrows to collation. Keeping two copies of the classifier would let them drift, and neither pydurma-ui (a web app) nor Pydurma (collation only) is the right place for orthography rules and language models.

## Consequences

BoCritic is built first, against Pydurma, BoOrtho and pydurma-ui as they are today, without changing any of them. The other repositories are updated afterwards to follow BoCritic. So BoCritic only uses their public behaviour, and it takes ideas and code from pydurma-ui rather than waiting for pydurma-ui to change.

## Example

What two copies lead to: at ཕུང་པོ / ཕུང་བོ, pydurma-ui's classifier said `case_marker/allomorph` and BoCritic's `variant_spelling`, because only BoCritic asked BoOrtho. By the time they were compared, 103 of the demos' 9,950 readings were classed differently (ADR 0012).

| Step | Whose |
| --- | --- |
| Align ཕུང་པོ with ཕུང་བོ | Pydurma |
| Say it is a `variant_spelling`, and propose ཕུང་པོ | BoCritic |
| Show it, let the reviewer accept or refuse, store that, export the edition | pydurma-ui |

Updated 2026-12-28: pydurma-ui is being moved over in steps. Its classifier and location finder are now BoCritic's; its reading weigher, witness families and proposers are still its own.
