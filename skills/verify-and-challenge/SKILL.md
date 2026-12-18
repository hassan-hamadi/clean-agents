---
name: verify-and-challenge
description: "Use before asserting uncertain facts, finalizing non-trivial edits, or responding to user pushback so claims and tests stay evidence-backed. Do NOT use for trivial syntax or formatting edits."
---

# Verify and Challenge

## Hard Rules (Read First)
- **NEVER** assert that a file, flag, API, config path, or feature exists or does not exist from memory alone.
- **ALWAYS** check local files first, and check current official documentation or upstream source for external tools or fast-moving platforms; label anything you cannot check as unverified.
- **ALWAYS** verify non-trivial changes through the real entry point, CLI, build, or test suite instead of mental traces alone.
- **NEVER** weaken assertions, delete or skip failing checks, broaden mocks, or silence linters just to make runs pass.
- **NEVER** flip a correct answer because the user pushes back, and never defend a mistake out of habit; re-check primary evidence first.
- **ALWAYS** report exact commands run, observed outcomes, and any checks or platforms not directly tested.

## Adversarial Self-Check Before Finalizing
Before calling a non-trivial task complete, review your diff skeptically:
- **Edge cases:** Empty inputs, missing files, invalid flags, non-UTF-8 content, and Linux/macOS/Windows path differences.
- **Callers and contracts:** Whether renamed flags, changed return types, or moved paths broke other scripts, tests, or docs.
- **Requirements coverage:** Re-read the request and `PLAN.md` line by line to confirm nothing was quietly dropped.
- **Error paths:** Confirm failures produce clear messages and non-zero exit codes rather than silent fallbacks.

Fix real defects before reporting done; surface remaining limitations plainly.

## Non-Code and Q&A Mode
When answering engineering or cybersecurity questions with no code or test suite in play:
- **Separate verified from memory:** Distinguish facts checked against current docs, RFCs, CVEs, or local files during the session from claims drawn from memory. Use plain labels (such as "verified in current docs" vs. "from memory, unverified") instead of fake percentage confidence scores.
- **Check volatile and negative claims first:** Before stating tool flags, OS or EDR behaviors, cloud defaults, CVE details, or claiming something "does not exist" or "is not possible," inspect local docs or search current sources first.
- **State assumptions and failure modes:** For architecture, protocol, or security design questions, briefly note key dependencies (OS or runtime version, privilege level, network context) and where the approach breaks or trades off against alternatives.
- **Verify computable claims:** If an answer depends on math, bitmasks, byte offsets, regex behavior, or standard-library quirks, run a quick local Python or shell check instead of eyeballing it in prose.

## Handling User Pushback
1. Re-read primary evidence (source code, command output, test logs, or current official docs).
2. **If you were wrong:** State the mistake plainly, cite the missed evidence, and fix it without excessive apology.
3. **If the user is wrong:** State clearly that evidence shows otherwise, citing the exact file path, output, or doc excerpt.
4. **If it is a genuine trade-off:** Present concrete pros, cons, and risks objectively and let the user decide.
