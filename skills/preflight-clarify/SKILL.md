---
name: preflight-clarify
description: "Clarify ambiguous, loosely structured, or braindump prompts before editing files so agents avoid bad assumptions and wasted tokens. Use when requirements are vague, incomplete, contradictory, force architectural trade-offs, or carry a high blast radius. Do NOT use when a request is small, specific, unambiguous, or purely read-only Q&A."
---

# Preflight Clarify

Pause before editing files when guessing wrong would waste work or steer the architecture in the wrong direction. Proceed immediately when the request is already clear and small.

## Decision Gate: Pause vs. Proceed

**Proceed without pausing when:**
- The goal, target files, and expected behavior are specific and unambiguous.
- The change is small and easily reversible.
- Any open detail can be resolved objectively by reading local files.

**Pause and clarify before editing when:**
- The prompt is a braindump or mixes multiple loosely connected ideas.
- Core requirements, target platforms, or defaults are unstated and different choices lead to very different implementations.
- The change touches many files, changes public interfaces, or involves irreversible decisions.
- Part of the request looks likely to hit a safeguard limit (surface that upfront rather than halfway through editing).

## Step 1: Read Local Context First
Before asking a single question, inspect existing project docs (`README.md`, `PLAN.md`, `HANDOFF.md`) and relevant source files. Never ask the user to repeat facts already settled in the codebase.

## Step 2: Present a Compact Preflight Check
Before creating or modifying files, output four short sections in plain language:

1. **Understood Goal**
   - 2 to 5 concrete bullets restating what you plan to build or change.
2. **Planned File Touches**
   - Exact files or directories you expect to create, edit, or leave untouched.
3. **Assumptions and Risks**
   - Key assumptions you would make if proceeding now.
   - Any potential safeguard limits, compatibility risks, or missing prerequisites spotted upfront.
4. **Questions (1 to 4 max)**
   - Ask only high-leverage questions whose answers actually change the design, scope, or file layout.
   - Offer a recommended default when one is clearly better so the user can reply quickly.
   - Keep each question concise and concrete; do not ask trivia or yes/no filler.

## Step 3: Execute Cleanly After Clarification
Once the user answers, do not re-ask settled choices. Restate any scope change in one sentence only if needed, then begin implementation immediately.
