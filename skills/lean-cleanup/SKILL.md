---
name: lean-cleanup
description: "Use after substantial edits or messy debugging to strip dead code, drive-by changes, and silent error swallowing while preserving behavior. Do NOT use before an end-to-end path works or for repo-wide reformatting."
---

# Lean Cleanup

## Hard Rules (Read First)
- **ALWAYS** verify baseline tests or entry-point checks pass before removing or refactoring code, and re-run the exact same checks afterward.
- **ALWAYS** use read-only git commands (`git status`, `git diff`, `git diff --stat`) unless write commands are allowed by the active git policy.
- **ALWAYS** execute the bundled deterministic diff checker via `python3 <skill-dir>/scripts/check_diff.py` from the target repo (or pass `--cwd <target-repo>`), and use `--help` instead of reading its source code into context.
- **NEVER** leave unrelated drive-by edits, formatting churn, unused imports/helpers, debug logs, or speculative hooks in the diff.
- **NEVER** leave broad silent error-swallowing handlers (`except: pass`, `except Exception: pass`, empty `catch {}`); use narrow exception types or explicit error reporting.
- **NEVER** delete comments that document real constraints, invariants, or non-obvious decisions; remove only comments that narrate obvious syntax.

## Cleanup Procedure
1. **Confirm Baseline:** Run existing tests, validators, or entry-point commands and record passing results.
2. **Run Deterministic Diff Scan:** Execute `python3 <skill-dir>/scripts/check_diff.py --help` (once if needed) and run `check_diff.py` in the target repo (defaults to unstaged diff; pass `--staged` for staged changes or `--base <ref>` for branch/commit ranges such as `--base main` or `--base HEAD~3`) to catch added em dashes, `SAFEGUARD-OMITTED` markers, placeholder strings outside test files, and broad error-swallowing blocks.
3. **Audit Scope:** Inspect `git status` and `git diff` against the original request; revert any drive-by edits outside scope.
4. **Simplify and Tighten:** Strip dead code, leftover temp files, and single-use pass-through abstractions; replace silent catch-alls with explicit handling.
5. **Re-Verify:** Re-run the exact Step 1 checks and `check_diff.py`, confirm exit code 0, and summarize briefly what was removed or simplified.
