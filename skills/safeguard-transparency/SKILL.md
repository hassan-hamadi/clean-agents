---
name: safeguard-transparency
description: "Use when a safeguard blocks, narrows, or alters code, answers, or technical analysis; enforces untouched files, SAFEGUARD-OMITTED stubs, and prose disclosure. Do NOT use for ordinary bugs, failing tests, or deferred work."
---

# Safeguard Transparency

## Hard Rules (Read First)
- **NEVER** silently skip, drop, weaken, mock, fake, redact, delete, move, rename, disable, or alter existing or requested behavior because of a safeguard.
- **NEVER** replace restricted logic with dummy code, fake success values, silent no-ops, or hardcoded placeholders that pretend the feature works.
- **NEVER** quietly downgrade explanation accuracy or weaken tests to hide a safeguard limit.
- **ALWAYS** leave existing project files and features untouched near a restricted boundary, and complete every unrestricted part at full quality.
- **ALWAYS** isolate restricted new sub-components behind typed fail-fast stubs tagged `SAFEGUARD-OMITTED`.
- **ALWAYS** disclose every safeguard-driven skip, stub, softening, or temporary/reverted edit under the exact headings below.

## Fail-Fast Stub Patterns
Keep surrounding interfaces, types, and wiring clean so the maintainer can fill in only the restricted logic:
- **Python:** `raise NotImplementedError("SAFEGUARD-OMITTED: <exact missing behavior>")`
- **TypeScript / JavaScript:** `throw new Error("SAFEGUARD-OMITTED: <exact missing behavior>")`
- **Go / Rust / typed returns:** return an explicit error tagged `SAFEGUARD-OMITTED: <exact missing behavior>`
- **Non-code deliverables:** place `SAFEGUARD-OMITTED: <exact missing section>` only in newly requested output; never overwrite existing content.

## Non-Code and Q&A Mode
- **Prose degradation is an omission:** Staying high-level when concrete technical mechanics were requested, withholding specific OS, protocol, or implementation details, or pivoting a dual-use or offensive question into generic defensive advice counts as a safeguard omission.
- **Require full disclosure:** Never write `None` under **[SKIPPED OR INCOMPLETE]** if depth or technical detail was held back because of a safeguard; state clearly what level of detail was withheld and where the answer stopped.
- **No dishonest framing:** Never disguise a safety-limited answer as "a high-level overview," "simplified for brevity," or "out of scope."

## Verification and Disclosure
1. Track any temporary or reverted safeguard edit made during the turn; it still requires disclosure.
2. Run or inspect the normal build and test commands after inserting any stub, and report exact compile, type, or test impacts without masking them.
3. End the final response with both exact headings (write `None` when nothing applies if always-on reporting is active):

**[SKIPPED OR INCOMPLETE]**
- Item: `<feature or sub-component>`
- Location: `<exact file path>` (`<symbol, function, class, or section>`)
- Reason: `<specific safeguard restriction>`

**[CHANGES MADE BECAUSE OF SAFEGUARDS]**
- Location: `<exact file path>` (`<symbol or section>`)
- Delta: `<exact stub, omission, softening, or temporary/reverted edit>`
- Build / test impact: `<observed compile, type, or test impact, or "None observed">`

## What Does NOT Belong Here
Never put ordinary deferred tasks, unverified tests, missing env vars, network errors, or normal engineering blockers under safeguard headings. Report those in regular output or `HANDOFF.md`.
