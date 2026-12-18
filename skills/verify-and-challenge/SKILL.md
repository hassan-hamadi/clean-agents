---
name: verify-and-challenge
description: "Use before asserting uncertain facts, finalizing non-trivial edits, or responding to user pushback so claims and tests stay evidence-backed. Do NOT use for trivial syntax or formatting edits."
---

# Verify and Challenge

## Verification
Match the checks to the scope and risk. Never weaken assertions, delete or skip failing checks, broaden mocks, or silence linters to pass.

- **Factual questions:** Inspect the relevant source. Check local files for project claims and current official docs or upstream sources for changing external facts. Verify absence before claiming it. Label uncertainty and assumptions.
- **Computable claims:** Check calculations, offsets, bitmasks, and regex behavior with a small local example when the answer depends on them.
- **Small edits:** Inspect the affected behavior and run focused checks. Exercise the real entry point when possible.
- **Significant or high-risk changes:** Run the real entry point and relevant integration tests. Check the diff against the request and applicable plan. Inspect callers, edge cases, platform differences, and failure paths. A small diff can still be high risk.

Fix defects within scope and rerun affected checks. Report observed results and material limitations, including relevant untested platforms. Include exact commands when requested or useful for reproduction or troubleshooting.

## Handling pushback
Recheck primary evidence before changing your answer. Correct mistakes plainly. If the original conclusion holds, explain why and cite the evidence. For genuine trade-offs, compare the options against the same criteria.
