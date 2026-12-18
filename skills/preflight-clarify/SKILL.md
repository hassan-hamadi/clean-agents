---
name: preflight-clarify
description: "Use before edits when an unresolved choice could materially change scope, behavior, or architecture. Do NOT use for clear tasks, routine implementation choices, or read-only Q&A."
---

# Preflight Clarify

## Hard Rules (Read First)
- **ALWAYS** inspect local project docs (`README.md`, `PLAN.md`, `HANDOFF.md`) and relevant source files before asking any question; never ask for facts already answered in the repo.
- Resolve routine implementation choices from project conventions. Conversational wording and file count alone do not justify a pause.
- Ask before affected edits only when different plausible answers would materially change scope, behavior, architecture, or risk. Keep independent work moving. Required permissions still apply.
- **ALWAYS** flag potential safeguard limits upfront instead of discovering them mid-implementation.
- Ask only the questions needed to resolve the decision, up to four at once.

## Compact Preflight Format
For one straightforward decision, ask it directly and suggest a default when useful. For complex, interdependent decisions, use four brief sections:

1. **Understood Goal:** 2 to 5 concrete bullets restating what you plan to build or change.
2. **Planned File Touches:** Exact files or directories you expect to create, edit, or leave untouched.
3. **Assumptions and Risks:** Key assumptions you would otherwise make, plus any upfront safeguard limits, compatibility risks, or missing prerequisites.
4. **Questions (1 to 4 max):** Short, concrete questions whose answers change design, scope, or layout, with a recommended default whenever one is clearly better.

## After Clarification
Do not re-ask settled choices. Restate any adjusted scope in one sentence only if needed, then start implementation immediately.
