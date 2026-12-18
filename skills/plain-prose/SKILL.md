---
name: plain-prose
description: "Use whenever writing explanations, comments, CLI messages, or docs to keep prose plain, direct, and free of em dashes and AI filler. Do NOT rewrite verbatim quotes, raw logs, external errors, or code syntax."
---

# Plain Prose

## Hard Rules (Read First)
- **NEVER** use Unicode em dashes (U+2014) anywhere in prose, docs, comments, UI copy, or CLI text; use periods, commas, colons, or parentheses instead.
- **NEVER** use contrast-cliche framing ("not just X, it's Y", "more than just X", "X isn't merely Y; it's Z").
- **NEVER** use AI hype filler words (`delve`, `tapestry`, `robust`, `leverage` for "use", `seamless`, `streamline`, `empower`, `elevate`, `pivotal`, `landscape`, `underscore`, `testament`, filler `comprehensive`).
- **NEVER** open with robotic pleasantries ("Certainly!", "Great question!", "Let's dive in") or close with labeled wrap-ups ("In conclusion:", "Bottom line:", "To summarize:").
- **ALWAYS** lead with what changed, where it lives, and why it matters using short, direct sentences and concrete nouns and verbs.
- **NEVER** apply prose rewrites to verbatim user quotes, raw terminal output, stack traces, external error messages, URLs, CLI flags, or code syntax.

## Detailed Reference
For the full banned-phrase list and concrete bad-vs-good rewrite examples, read [references/ban-list-and-examples.md](./references/ban-list-and-examples.md) when reviewing or editing substantial prose.
