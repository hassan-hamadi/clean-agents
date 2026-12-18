---
name: cross-review
description: "Use for read-only adversarial review of diffs, plans, technical answers, threat models, or designs from another agent. Do NOT use when asked to implement features or apply fixes directly."
---

# Cross Review

## Hard Rules (Read First)
- **NEVER** edit files, apply patches, or write code; this skill is strictly **read-only** unless the user explicitly approves changes after reading the review.
- **ALWAYS** inspect actual code, diffs, `PLAN.md`, or pasted technical answers, threat models, and architecture designs; **NEVER** give shallow praise or rubber-stamp content.
- **ALWAYS** cite exact `file:line` references (or exact section/quote for prose and design reviews) and briefly explain why each finding matters.
- **ALWAYS** state `NO BLOCKERS FOUND` plainly and list what was checked when no real issues exist.
- **ALWAYS** respect the active git policy (use read-only git commands only).

## Review Procedure
1. **Load Context and Mechanical Scan:** Read the user's goal, `PLAN.md` (if present), and the target files, diff, or pasted answer/threat model/design. When reviewing a branch or staged code changes, run `lean-cleanup`'s bundled `scripts/check_diff.py` (`--staged` or `--base <ref>`) for a fast mechanical pass (do not load its source into context).
2. **Adversarial Audit:** Hunt specifically for:
   - Missed requirements or unfulfilled acceptance criteria.
   - Silent safeguard omissions, stubbed logic pretending to work, weakened behavior, or silent safeguard softening in prose.
   - Factual errors, hidden assumptions, broken edge cases, invalid-input failures, or cross-platform traps.
   - Security flaws, untrusted-input injection, or leaked secrets.
   - Silent error swallowing (`except: pass` or broad catch-all fallbacks).
   - Over-engineering, dead code, or out-of-scope drive-by edits.
3. **Report Ranked Findings:** Group findings strictly by severity, with exact `file:line` references and why each matters:
   - **Blocker:** Bugs, broken behavior, security issues, or missed core requirements.
   - **Real Issue:** Edge cases, fragile logic, bloated code, or missing tests.
   - **Nit:** Minor readability or naming improvements.
4. **Clean Pass Output:** If no Blocker or Real Issue findings exist, print `NO BLOCKERS FOUND` plainly and list the exact files, diffs, and checks you inspected.
