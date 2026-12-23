
# BoCritic

<!-- This is the project's homepage -->

BoCritic turns a collated edition of a Tibetan text into a proposed critical edition. At every variant location, the places where the witnesses disagree, it classifies the difference, proposes the edition's text and gives the reason, for a human reviewer to accept or change.

- **Input**: [Pydurma](https://github.com/buda-base/pydurma)'s post-processed token matrix, with each witness's original text and siglum, base witness first.
- **Output**: a `CriticalEdition`: the base text with every proposal applied, and a note at each variant location with all the readings, their witnesses and difference classes, the resolution tag, and the rule or score breakdown behind the proposal.

Proposals come from orthography rules ([BoOrtho](https://github.com/WeBuddhist/BoOrtho)'s lexicons and particle rules, the Sanskrit family majority, the edition's typographic conventions) where a rule can choose, and from weighing everywhere else: family support × syllable validity, and fluency in context (KenLM, the ByT5 spell checker or both) when a model is given. BoCritic only proposes readings some witness has, and every weighed proposal is tagged with how sure it was, so a reviewer can start with the doubtful ones.

BoCritic does not collate (Pydurma does) and does not store or review decisions (pydurma-ui does).

- [Getting started](getting-started.md): install, collate, propose, read the result.
- [Reference](reference.md): the API, resolution tags, difference classes and the result's fields.
- [How it works](background.md): the pipeline step by step, and the decisions behind it.
- [Examples](examples.md): the demo collations and what BoCritic makes of them.
