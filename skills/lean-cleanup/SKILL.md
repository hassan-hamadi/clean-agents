---
name: lean-cleanup
description: "Audit changed files and diffs to revert drive-by edits, remove dead code and temporary scaffolding, eliminate silent error swallowing, and simplify bloated implementations while preserving verified behavior. Use after substantial feature work, messy debugging, or refactors before wrapping up. Do NOT use on early greenfield work before an end-to-end path runs, or for unrelated repo-wide reformatting."
---

# Lean Cleanup

Tighten the diff after getting a feature working so only clean, necessary, in-scope code ships.

## Git Safety Check
Use read-only git commands (`git status`, `git diff`, `git diff --stat`) to inspect workspace changes when inside a git repository. Follow the active git policy before running any git write command.

## Step 1: Verify Baseline Before Cleanup
Run the normal tests, validator, or entry-point command before removing or refactoring anything. Record the passing baseline so you can confirm cleanup does not alter intended behavior.

## Step 2: Audit Scope and Revert Drive-By Edits
Inspect every modified file and diff hunk against the original request:
- Revert accidental formatting churn, unrelated renames, or edits in files outside the task scope.
- Remove speculative hooks, unused config options, or future-proofing not requested for the current milestone.

## Step 3: Strip Dead Code and Premature Abstractions
Check all touched files for:
- Unused imports, variables, parameters, helper functions, and dead branches.
- Leftover debug logs, temporary files, scratch comments, and commented-out code blocks.
- Over-engineered wrappers (single-use helper classes, pass-through layers, premature base classes) that obscure simple control flow. Inline or simplify them when direct code is clearer.

## Step 4: Remove Silent Error Swallowing and Comment Noise
- Audit every `try/except`, `try/catch`, or error branch you added or touched.
- Replace broad catch-all handlers (`except Exception: pass`, empty `catch {}`, silent default returns that hide failures) with narrow exception types, explicit error reporting, or clean propagation.
- Keep comments strictly for constraints, invariants, and non-obvious decisions. Delete comments that merely narrate obvious syntax.

## Step 5: Re-Verify Behavior After Cleanup
Re-run the exact checks from Step 1 (plus any linter or validator in the repo). Confirm behavior is unchanged, then summarize briefly what was removed or simplified.
