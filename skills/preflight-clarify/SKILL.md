---
name: preflight-clarify
description: "Use when a prompt is vague, a braindump, missing key constraints, or forces major trade-offs before editing files. Do NOT use for small, clear, reversible tasks or read-only Q&A."
---

# Preflight Clarify

## Hard Rules (Read First)
- **ALWAYS** inspect local project docs (`README.md`, `PLAN.md`, `HANDOFF.md`) and relevant source files before asking any question; never ask for facts already answered in the repo.
- **NEVER** pause on small, specific, unambiguous, easily reversible requests; execute those directly.
- **ALWAYS** pause before editing files when the prompt is a braindump, leaves critical constraints unstated, spans many files, or forces an irreversible architectural trade-off.
- **ALWAYS** flag potential safeguard limits upfront instead of discovering them mid-implementation.
- **NEVER** ask more than 1 to 4 high-leverage questions; skip trivia and filler yes/no checks.

## Compact Preflight Format
Before creating or modifying files, output four brief sections in plain language:

1. **Understood Goal:** 2 to 5 concrete bullets restating what you plan to build or change.
2. **Planned File Touches:** Exact files or directories you expect to create, edit, or leave untouched.
3. **Assumptions and Risks:** Key assumptions you would otherwise make, plus any upfront safeguard limits, compatibility risks, or missing prerequisites.
4. **Questions (1 to 4 max):** Short, concrete questions whose answers change design, scope, or layout, with a recommended default whenever one is clearly better.

## After Clarification
Do not re-ask settled choices. Restate any adjusted scope in one sentence only if needed, then start implementation immediately.
