---
name: project-docs
description: "Run one-time project documentation onboarding (.agents/docs-config.md), maintain human-first README and PLAN docs, and rewrite reasoning-first HANDOFF.md files in place. Use when setting up docs for a repo, updating README/PLAN/HANDOFF, finishing milestones, or handing off work between sessions. Do NOT use for inline code comments only or unrelated code refactors."
---

# Project Docs

Keep repository documentation clear, synced with reality, and lightweight without re-asking setup questions on every session. Follow `plain-prose` in every document (zero em dashes, direct language, no filler).

## Part 1: One-Time Project Onboarding (`.agents/docs-config.md`)

Before creating or reorganizing project documentation in a repository:
1. Check whether `.agents/docs-config.md` already exists.
2. **If it exists:** Read it and follow its rules silently. Do not re-ask settled doc questions.
3. **If it is missing:** Ask once with short, direct questions to settle:
   - **Active docs:** Which docs to maintain (`README.md`, `PLAN.md`, `HANDOFF.md`, and any optional docs such as `ARCHITECTURE.md`).
   - **Public vs. local-only split:** Which docs are committed to git and which stay local-only (for example, committed `README.md` with local-only `PLAN.md` and `HANDOFF.md`).
   - **Ignore method for local-only docs:** `.gitignore` (shared across the repo) vs. `.git/info/exclude` (local machine only, keeps repo files clean). Respect the active git policy before modifying git files.
   - **`README.md` audience and depth:** End users, contributors, or internal team; quickstart vs. full reference.
   - **Tracking `.agents/docs-config.md`:** Commit it for shared repo conventions or keep it local-only via `.git/info/exclude`.
4. Save the answers concisely in `.agents/docs-config.md` (unless the user prefers not to create that file in the current repo).

## Part 2: Document Roles and Standards

Keep every doc truthful to the current files, flags, and commands. Update affected docs when code behavior changes.

- **`README.md`:** Written for humans visiting the repository. State what the project solves, give copy-pasteable install/quickstart steps that work, document core options and caveats, and keep structure scannable. Never link to local-only working docs (`PLAN.md`, `HANDOFF.md`) from a public `README.md`.
- **`PLAN.md`:** Ordered milestones with concrete deliverables and testable acceptance criteria. Update when scope changes; keep it actionable rather than prose-heavy.
- **`HANDOFF.md`:** Compact, reasoning-first continuity file for the next session (rules below).
- **Optional docs:** Create extra docs only when requested or configured in `.agents/docs-config.md`. Avoid sprawling doc folders that drift out of date.

## Part 3: `HANDOFF.md` Standard (Reasoning-First, Rewrite in Place)

- **Rewrite in place:** Replace outdated state directly instead of appending chronological logs. Any agent can read files or run `git diff` to see *what* changed; `HANDOFF.md` exists to capture *why* choices were made, what was rejected, and what the user already clarified.
- **Length target:** Soft cap of ~150 lines. Trim stale detail as milestones close.
- **Required sections (in this order):**
  1. `## Current State` - Brief snapshot of what is complete, in progress, and remaining.
  2. `## Decisions & Reasoning` - Numbered key decisions with brief rationale and explicitly rejected alternatives.
  3. `## Gotchas & Constraints` - Environment quirks, strict user rules, non-obvious invariants, and known traps.
  4. `## Verification State` - Exact checks run and their outcomes, plus what has not been tested yet.
  5. `## Safeguard Omissions` - Any safeguard-driven skips or stubs with exact file paths and symbols, or `None`.
  6. `## Exact Next Step` - The immediate concrete action to pick up next.
  7. `## Completed History` - Rolling list of the 5 most recent completed milestones or items; drop older entries to stay within the line budget.
