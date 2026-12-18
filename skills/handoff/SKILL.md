---
name: handoff
description: "Use when closing out a thread, switching chats, or stopping after repeated failed fixes or near context limits: snapshots repo state, rewrites HANDOFF.md, and prepares a prompt for chat switches. Do NOT use for README or PLAN-only edits."
---

# Handoff

## Hard Rules (Read First)
- **ALWAYS** build the handoff from real repo state (read-only git output and files on disk), never from chat memory alone.
- **ALWAYS** respect the active git policy: read-only commands only, and ask first under a strict policy. **NEVER** commit, stage, or stash on the user's behalf.
- **ALWAYS** overwrite `HANDOFF.md` in place. **NEVER** append session logs. Keep it under ~150 lines with a rolling 5-item Completed History.
- **ALWAYS** put *why* (decisions, rejected alternatives, gotchas) ahead of raw diffs, and list only verification you actually ran in this session.
- **ALWAYS** follow `plain-prose` and `.agents/docs-config.md` (if present) for doc locations and the public vs. local-only split.

## Workflow
1. **Snapshot repo state:** Run `git status`, `git diff --stat`, and `git log -n 3`. Record the branch, changed and untracked files, and recent commits. If the directory is not a git repo, say so and skip to Step 3.
2. **Mechanical diff check:** If uncommitted changes exist, run `lean-cleanup`'s bundled `scripts/check_diff.py` with `python3` from the target repo root (or pass `--cwd <repo>`), plus `--staged` when staged changes exist. Report every flagged em dash, `SAFEGUARD-OMITTED` marker, placeholder stub, or broad `except` block. Untracked files are not in the diff; name them. If the script is missing, say the scan was skipped.
3. **Rewrite `HANDOFF.md`:** Use this order. Omit empty decisions, gotchas, or history sections.
   1. `## Current State` (active branch, changed files, what is done, in progress, untouched)
   2. `## Decisions & Reasoning` (why, plus rejected alternatives)
   3. `## Gotchas & Constraints` (known traps and open risks)
   4. `## Verification State` (exact commands run, results, and unverified gaps)
   5. `## Safeguard Omissions` (`None` if nothing applies)
   6. `## Exact Next Step`
   7. `## Completed History` (rolling last 5 items)
   Update `PLAN.md` or `README.md` only if they drifted from reality during the session.
4. **Commit reminder:** When switching threads with uncommitted work, remind the user to review and commit manually.
5. **Next-chat prompt:** Only when switching chats, recommending a fresh session, or explicitly asked, finish with a short fenced block tailored to this task. Place any closing footer required by the always-on rules after it.

```text
Read HANDOFF.md first. Then inspect: <key files, most important first>.
Constraints and open risks: <active rules, policies, or risks>.
Next step: <exact next step from HANDOFF.md>.
<High-risk: "Start read-only: confirm the state matches HANDOFF.md and report before editing." | Straightforward: "Confirm the state matches HANDOFF.md, then continue.">
```
