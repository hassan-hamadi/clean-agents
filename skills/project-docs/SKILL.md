---
name: project-docs
description: "Use when manually initializing project docs, setting up .agents/docs-config.md, or writing and updating README or PLAN files. Do NOT use for HANDOFF.md close-outs (use handoff), inline code comments, or unrelated refactors."
---

# Project Docs

## Hard Rules (Read First)
- **ALWAYS** check for `.agents/docs-config.md` first; if it exists, follow it silently and never re-ask settled doc setup questions.
- **ALWAYS** support manual invocation to initialize project docs if onboarding was missed at session start.
- **ALWAYS** follow `plain-prose` in every document (zero em dashes, direct language, no AI filler) and keep commands, flags, and paths synced with real code.
- **NEVER** link to local-only working docs (`PLAN.md`, `HANDOFF.md`) from a public `README.md`.
- **NEVER** close out a thread or rewrite an existing `HANDOFF.md` here; the `handoff` skill owns session close-outs and `HANDOFF.md` rewrites.
- **ALWAYS** respect the active git policy before modifying `.gitignore` or `.git/info/exclude`.

## Manual Setup Mode and One-Time Onboarding (`.agents/docs-config.md`)
When `.agents/docs-config.md` is missing or when the user manually triggers `project-docs` setup (or asks to initialize project docs):
1. Ask once with short questions for:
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
