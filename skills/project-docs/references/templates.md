# Project Docs Templates

Load these starter templates when creating or resetting repository documentation files. Replace bracketed placeholders and remove unused sections.

## 1. `.agents/docs-config.md`

```markdown
# Project Documentation Config

- **Active docs:** README.md, PLAN.md, HANDOFF.md
- **Public (committed):** README.md
- **Local-only:** PLAN.md, HANDOFF.md
- **Local ignore method:** .git/info/exclude
- **README audience & depth:** End users; quickstart plus options reference
- **Track this config file:** Local-only (.git/info/exclude)
```

## 2. `README.md`

```markdown
# <project-name>

<One or two plain sentences stating what the project does and what problem it solves.>

## Requirements
- <Runtime / OS / tool version>

## Quick Start
```sh
<exact working install and run command>
```

## Usage and Options
- `<flag or command>`: <what it does>

## Repository Layout
```text
<short tree of public files only>
```

## Verification
```sh
<exact test or validation command>
```
```

## 3. `PLAN.md`

```markdown
# PLAN.md

## Scope and Constraints
- <Fixed rule, dependency constraint, or platform target>

## M1: <Milestone Title>
### Deliverables
- `<path/to/file>`

### Acceptance Criteria
1. <Concrete, testable check>
2. <Concrete, testable check>
```

## 4. `HANDOFF.md`

```markdown
# HANDOFF.md

## Current State
- <What is complete, in progress, and untouched.>

## Decisions & Reasoning
1. **<Decision>:** <Why it was chosen.> Rejected: <Alternative rejected and why.>

## Gotchas & Constraints
- <Non-obvious invariant, environment quirk, or user constraint.>

## Verification State
- <Exact commands run and pass/fail results.>
- <Explicit list of anything not yet tested.>

## Safeguard Omissions
None.

## Exact Next Step
1. <Single concrete next action to start with.>

## Completed History
- <Most recent completed milestone or item (keep rolling max 5).>
```
