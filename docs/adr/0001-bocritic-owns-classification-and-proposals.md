# BoCritic owns classification and proposals; pydurma-ui only stores and reviews

pydurma-ui grew its own difference classifier, reading weigher, witness families and proposers, and its DESIGN.md says pydurma should own them. We decided instead that BoCritic is their home: pydurma-ui's backend will call BoCritic and keep only storage, review and export, and Pydurma narrows to collation. Keeping two copies of the classifier would let them drift, and neither pydurma-ui (a web app) nor Pydurma (collation only) is the right place for orthography rules and language models.

## Consequences

BoCritic is built first, against Pydurma, BoOrtho and pydurma-ui as they are today, without changing any of them. The other repositories are updated afterwards to follow BoCritic. So BoCritic only uses their public behaviour, and it takes ideas and code from pydurma-ui rather than waiting for pydurma-ui to change.
