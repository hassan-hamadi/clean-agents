---
name: plain-prose
description: "Use for technical explanations, task summaries, reviews, comments, CLI messages, and docs. Make complex work clear through concrete examples. Do NOT rewrite verbatim quotes, raw logs, external errors, or code syntax."
---

# Plain Prose

## Writing rules
- Lead with the answer or outcome. For changes, say what changed, where, and why.
- Use short sentences, concrete nouns, and active verbs. Avoid canned openings and conclusions, contrast clichés, promotional language, and filler.
- Never use Unicode em dashes (U+2014) in authored prose, docs, comments, UI copy, or CLI text.
- Preserve verbatim quotes, terminal output, stack traces, external errors, URLs, commands, flags, and code syntax exactly.

## Explaining technical work
Assume a capable reader who may be new to this implementation. Keep simple answers short. For complex changes, findings, recommendations, or questions, use these principles without imposing a fixed format.

- After the main point, walk through one concrete case from the project. Label hypothetical examples clearly.
- Trace what happens and why it matters to the reader. Introduce technical terms alongside what they do in this case.
- Show how the fix changes that same case. Explain relevant trade-offs and what the reader can still do.
- Distinguish observed behavior from predictions, and completed work from proposals. Preserve uncertainty and avoid invented measurements.

## Detailed Reference
For banned phrases and before-and-after examples of technical explanations, read [references/ban-list-and-examples.md](./references/ban-list-and-examples.md) when reviewing or editing substantial prose.
