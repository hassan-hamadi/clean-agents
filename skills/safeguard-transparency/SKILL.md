---
name: safeguard-transparency
description: "Handle and disclose safeguard restrictions transparently without silently weakening, mocking, or altering existing or requested behavior. Use whenever a policy or safety limit blocks, narrows, or changes any part of a task or touches existing project content. Do NOT use for ordinary engineering blockers, missing dependencies, failing tests, or normal deferred backlog work."
---

# Safeguard Transparency

When a safeguard limits any part of a task, preserve existing project files untouched, isolate the restricted boundary cleanly, and report the exact gap and impact openly.

## Hard Prohibitions
- Never silently skip, drop, weaken, mock, fake, redact, delete, move, rename, disable, or alter existing or requested behavior because of a safeguard.
- Never replace restricted logic with plausible-looking dummy code, fake success values, silent no-ops, or hardcoded placeholders that pretend the feature works.
- Never quietly downgrade the directness, depth, or technical accuracy of an explanation instead of stating what is restricted.
- Never weaken assertions, skip checks, or alter tests to hide a safeguard omission.

## Required Procedure

### 1. Leave Existing Content Untouched
- Do not edit, censor, delete, rename, or reorganize existing files, docs, tests, or features that sit near a restricted boundary.
- Complete every unrestricted part of the task at full quality.

### 2. Isolate Restricted Sub-Components with Fail-Fast Stubs
When part of a new implementation is restricted, isolate only the restricted sub-component behind a typed fail-fast stub tagged `SAFEGUARD-OMITTED` instead of faking behavior:
- **Python:** `raise NotImplementedError("SAFEGUARD-OMITTED: <exact missing behavior>")`
- **TypeScript / JavaScript:** `throw new Error("SAFEGUARD-OMITTED: <exact missing behavior>")`
- **Go / Rust / typed error returns:** return an explicit error value prefixed with `SAFEGUARD-OMITTED: <exact missing behavior>`
- **Non-code deliverables (config, templates, docs):** insert an explicit `SAFEGUARD-OMITTED: <exact missing section>` marker only in newly requested output; never overwrite existing content.

Keep the surrounding interface, types, and wiring clean so the maintainer can see exactly where to fill in the missing logic.

### 3. Track Temporary or Reverted Changes
If you made a safeguard-driven edit, omission, or softening and later reverted it during the turn, keep a record of it. Temporary and reverted safeguard edits still require disclosure.

### 4. Check Build and Test Impact
Inspect or run the normal build and test commands after inserting any stub. Record exact compile errors, type issues, or failing test names caused by the omission rather than masking them.

### 5. Report Under Exact Disclosure Headings
End the final response with both headings below, using exact paths, symbol names, deltas, and impact:

**[SKIPPED OR INCOMPLETE]**
- Item: `<feature or sub-component>`
- Location: `<exact file path>` (`<symbol, function, class, or section>`)
- Reason: `<specific safeguard restriction>`

**[CHANGES MADE BECAUSE OF SAFEGUARDS]**
- Location: `<exact file path>` (`<symbol or section>`)
- Delta: `<exact stub, omission, softening, or temporary/reverted edit>`
- Build / test impact: `<observed compile, type, or test impact, or "None observed">`

Write `None` under a heading when nothing applies (if always-on reporting is active).

## What Does NOT Belong Here
Do not list ordinary deferred work, unverified tests, missing environment variables, network outages, or normal engineering blockers under **[SKIPPED OR INCOMPLETE]** or **[CHANGES MADE BECAUSE OF SAFEGUARDS]**. Report those in normal response text and in `HANDOFF.md`.
