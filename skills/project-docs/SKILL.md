---
name: project-docs
description: "Use for requested docs setup, unresolved documentation decisions, or writing and updating README or PLAN files. Do NOT use for HANDOFF.md close-outs (use handoff), inline code comments, or unrelated refactors."
---

# Project Docs

## Hard Rules (Read First)
- **ALWAYS** check for `.agents/docs-config.md` first; if it exists, follow it silently and never re-ask settled doc setup questions.
- Without a config, follow settled user preferences and existing docs, tracking and ignore conventions. Ask only about unresolved choices that affect the task. A missing config alone never starts setup.
- **ALWAYS** follow `plain-prose` in every document (zero em dashes, direct language, no AI filler) and keep commands, flags, and paths synced with real code.
- **NEVER** link to local-only working docs (`PLAN.md`, `HANDOFF.md`) from a public `README.md`.
- **NEVER** close out a thread or rewrite an existing `HANDOFF.md` here; the `handoff` skill owns session close-outs and `HANDOFF.md` rewrites.
- **ALWAYS** respect the active git policy before modifying `.gitignore` or `.git/info/exclude`.

## Documentation scope
- For typos and small fixes, update only docs that became inaccurate.
- For features, update affected user instructions and project status. For architectural decisions, record the rationale and rejected alternatives in the established project docs.
- Keep explicit documentation requests and required handoffs in scope.

## Manual Setup Mode and One-Time Onboarding (`.agents/docs-config.md`)
Run setup only when requested or when the task requires a new documentation structure. Routine edits, planning and handoffs do not authorize creating config, changing ignore rules or scaffolding extra docs.
1. Ask only about unsettled preferences relevant to setup:
   - Active docs to maintain (`README.md`, `PLAN.md`, `HANDOFF.md`, and any optional docs).
   - Public (committed) vs. local-only split.
   - Ignore method for local-only docs (`.gitignore` vs. `.git/info/exclude`).
   - `README.md` audience and depth (end users, contributors, internal; quickstart vs. reference).
   - Whether to track `.agents/docs-config.md` in git or keep it local-only.
2. Write `.agents/docs-config.md` concisely (unless the user opts out).
3. Update `.git/info/exclude` or `.gitignore` as chosen (following the active git policy).
4. Load [references/templates.md](./references/templates.md) and scaffold any missing starter docs (`README.md`, `PLAN.md`, `HANDOFF.md`) matching the chosen config.

## Starter Templates
Read [references/templates.md](./references/templates.md) only when creating, scaffolding, or resetting `.agents/docs-config.md`, `README.md`, `PLAN.md`, or `HANDOFF.md`.
