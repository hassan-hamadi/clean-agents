## Session Start and Project Docs
- At the start of a session in a repository:
  1. Check for `.agents/docs-config.md`. If it is missing and the session involves planning, handoffs, or creating/updating documentation, load `project-docs` to run the one-time onboarding flow instead of guessing preferences.
  2. Read active project docs that exist at the repo root (`README.md`, `PLAN.md`, `HANDOFF.md`) before proposing plans or editing code.
- When finishing a milestone, handing off work, or before context fills up, load `project-docs` and rewrite `HANDOFF.md` in place so reasoning, rejected alternatives, constraints, verification state, and the exact next step stay current.
