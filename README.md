# clean-agents

A modular, cross-agent kit of always-on rules (`AGENTS.md`) and eight reusable skills (`SKILL.md`), paired with a zero-dependency interactive installer, saved-state updater (`--update`), environment auditor (`--doctor`), and validator.

It targets recurring coding-agent failure modes across Antigravity, Claude Code, Codex, Cursor, Gemini CLI, and T3 Code:
- Silent safeguard skips, weakened behavior, or fake working stubs.
- Bad assumptions on vague or loosely structured prompts.
- Obvious AI writing patterns (including em dashes and filler prose).
- Drive-by edits, dead code, unnecessary dependencies, and silent error swallowing.
- Overconfident claims made from memory, sycophantic flipping under pushback, weakened test assertions, and prompt injection from untrusted repo or tool data.
- Context decay loops, lost reasoning, and repeated setup questions across sessions.

## Architecture

`clean-agents` splits guidance into two layers so always-on rules stay compact while detailed workflows and reference tables load only when needed:

1. **Always-on rules (`core/AGENTS.base.md` + policy snippets):** Core guardrails (including safeguard coverage across code, answers, and analysis, untrusted data boundaries, dependency discipline, and a 3-attempt context decay guard) composed from a small base file and selectable snippets for safeguard reporting, git permissions, and automatic doc checks. Worst-case combined size is ~5.6 KiB (65 lines, ~1,438 est. tokens), leaving 82.4% of Codex's cumulative 32 KiB chain free for project and nested `AGENTS.md` files, 76.0% headroom under Antigravity's 24 KB per-file cap, and 135 lines below Claude Code's 200-line `CLAUDE.md` ceiling.
2. **Eight modular skills (`skills/*/SKILL.md` + `references/` + helper script):** Tool-agnostic `agentskills.io` modules with hard rules front-loaded in the first 15 lines and short YAML descriptions (178 to 237 chars) so all eight combined use only ~448 tokens (~22.4%) of Claude Code's tight 1% (~2,000-token) skill listing budget. Heavy rewrite tables and doc templates live in `references/` files loaded on demand, and `lean-cleanup` bundles a deterministic `scripts/check_diff.py` diff scanner shared with `cross-review`.

## Quick Start

Requires Python 3.8 or newer (standard library only, no third-party packages).

**Linux / macOS:**
```sh
git clone https://github.com/hassan-hamadi/clean-agents.git && ./clean-agents/install.sh
```

**Windows (PowerShell):**
```powershell
git clone https://github.com/hassan-hamadi/clean-agents.git; .\clean-agents\install.ps1
```

Both wrappers resolve the cloned `clean-agents` directory from their own script path while keeping your current directory as the default target for project-scoped installs. If you select **Symlink** mode, keep the cloned `clean-agents` directory in place so future `git pull` updates apply live; pick **Copy** mode for standalone files or Windows setups without symlink privileges. Skill folders that Antigravity reads always get copies, even in Symlink mode, so run `--update` after `git pull` to refresh them.

### Common Commands

Run these from inside your cloned `clean-agents` directory (or via `./clean-agents/install.sh` / `.\clean-agents\install.ps1`):

```sh
# Preview exact target paths without modifying any files
./install.sh --dry-run

# Re-render rules and re-sync skills (including newly added skills) from saved selections
./install.sh --update

# Windows PowerShell equivalent
.\install.ps1 -Update

# Audit installed paths, broken symlinks, stale skill copies, duplicate skills, and Codex/Claude budgets (read-only)
./install.sh --doctor

# Non-interactive project install using a 1-line '@AGENTS.md' pointer in CLAUDE.md
./install.sh --agents codex,claude --scope project --claude-pointer --mode symlink --yes

# Print assembled rules to stdout (useful for pasting into Cursor Settings > Rules)
./install.sh --print-rules --footer always --git-policy readonly --docs-auto enabled

# Cleanly remove managed rule blocks, clean-agents skills, and saved state (preserves user rules and custom skills)
./install.sh --uninstall
```

## Installer Options and Saved State

The interactive installer prompts for key decisions, prints an explicit pre-apply summary of every target path before writing anything, and saves your selections to a small JSON state file (`~/.config/clean-agents/state.json` on Linux/macOS, `%APPDATA%\clean-agents\state.json` on Windows, or `.agents/clean-agents-state.json` for project scope) so `./install.sh --update` or `.\install.ps1 -Update` can refresh rules and copied/newly added skills in one command without re-answering prompts. Running `--uninstall` cleans up the saved state file as well.

1. **Target agents (multi-select):** Antigravity, Claude Code, Codex, Cursor, Gemini CLI, T3 Code, and Project-local (`.agents/`).
2. **Scope:** Global (user home) or Project repository.
3. **Skill install mode:** Symlink (live updates) or Copy (standalone files; graceful fallback/prompt if Windows lacks symlink privileges). Antigravity skill folders always get copies (see the Antigravity row below).
4. **Existing rule file handling:** Inject/update inside managed markers (`<!-- BEGIN CLEAN-AGENTS -->` ... `<!-- END CLEAN-AGENTS -->`) so your own rules stay intact, or Overwrite (with optional `.bak` backup). When installing for **Claude Code** at project scope (or alongside a sibling `AGENTS.md`), you can choose a 1-line `@AGENTS.md` pointer at the top of `CLAUDE.md` (`--claude-pointer`) instead of duplicating full rules.
5. **Skill selection:** All 8 skills (tracks newly added skills on `--update`) or individual toggles.
6. **Policy toggles:**
   - **Safeguard footer:** Always-on (default; ends responses with `[SKIPPED OR INCOMPLETE]` strictly for safeguard omissions and `[CHANGES MADE BECAUSE OF SAFEGUARDS]`) vs. Triggered-only.
   - **Git policy:** Read-only allowed / writes require permission (default) vs. Strict (ask before every git command) vs. Unrestricted normal git. Destructive actions (`rm -rf`, force pushes, hard resets, database drops, edits outside workspace) always require explicit confirmation under every mode.
   - **Auto project-docs & `HANDOFF.md`:** Enabled (default; checks `.agents/docs-config.md` and active repo docs at session start) vs. Manual-only.

## Skill visibility

An explicit request or a matching trigger activates a skill. Mentioning its name alone is insufficient. The agent announces each skill once per task when it first uses it, including third-party skills. For example, you might see “Using `preflight-clarify` because the request leaves the storage format open.”

Every final response lists the skills used for that response before any safeguard headings.

**[SKILLS USED]**
- `preflight-clarify` for the unresolved storage format.
- `plain-prose` for the user-facing explanation.

An empty list reads `None`. The agent reports failed loads separately. Skills already in context count when applied. The report reflects what the agent says it used and cannot independently verify compliance.

Visibility is always on. Run `--update` to refresh an existing installation, then start a new session.

## Included Skills

| Skill | What it prevents | Key extras |
|---|---|---|
| `safeguard-transparency` | Silent skips, altered code, fake stubs, and softened Q&A answers | Front-loaded hard rules, typed `SAFEGUARD-OMITTED` stubs, non-code prose omission disclosure, exact path/symbol reporting |
| `preflight-clarify` | Bad assumptions and wasted turns on vague prompts | Asks only about unresolved decisions that materially affect the outcome. Uses a structured preflight for complex decisions. Informal wording and file count alone do not trigger it. |
| `verify-and-challenge` | Stale claims, sycophantic flipping, weakened tests, unverified Q&A | Matches checks to risk, verifies claims against primary sources, and reports results and relevant gaps. Includes commands when requested or useful for reproduction or troubleshooting. |
| `cross-review` | Rubber-stamped reviews, missed bugs, and soft prose/design critiques | Strictly read-only adversarial review of diffs, plans, pasted answers, threat models, and designs with ranked Blocker / Real Issue / Nit findings (or `NO BLOCKERS FOUND`) |
| `lean-cleanup` | Dead code, drive-by edits, silent error swallowing | Bundles `scripts/check_diff.py` (unstaged default, `--staged`, `--base <ref>`) to scan diffs for em dashes, `SAFEGUARD-OMITTED`, placeholders, and broad `except` blocks |
| `plain-prose` | Jargon, filler, and hard-to-follow task summaries | Walks through a concrete case to explain the cause, impact, and fix. Separates verified results from proposals and keeps simple answers short. Preserves verbatim text and technical output. See [examples and banned phrases](skills/plain-prose/references/ban-list-and-examples.md). |
| `project-docs` | Unreadable docs and repeated setup questions | Updates affected docs in proportion to the change. Follows established conventions even without `.agents/docs-config.md`. Runs setup only on request or when a new docs structure is needed. Includes `README.md` and `PLAN.md` templates in `references/templates.md`. Defers thread close-outs and `HANDOFF.md` rewrites to `handoff` |
| `handoff` | Lost reasoning, bloated handoffs, and cold starts in the next chat | Checks repo state and the diff, then rewrites `HANDOFF.md` in place with decisions and verification results. Provides a prompt for chat switches, recommended restarts, or explicit requests. |

## Supported Agents and Discovery Paths

The installer uses verified global and project paths and warns before writing when selected agents scan overlapping directories:

| Target | Global rules | Global skills | Project rules | Project skills | Notes |
|---|---|---|---|---|---|
| **Antigravity** | `~/.gemini/AGENTS.md` | `~/.gemini/config/skills/` | `AGENTS.md` | `.agents/skills/` | Also reads `~/.gemini/GEMINI.md`. Native `agy` also scans `~/.agents/skills/`, but T3 Code's Antigravity provider lists only `~/.gemini/config/skills/`, so the installer always installs skills there. Antigravity resolves symlinks before its workspace boundary check and refuses skills linked into a repo outside the active workspace, so its skill folders get copies even in Symlink mode; `--update` refreshes them and `--doctor` flags stale copies. If paired with Gemini CLI, the installer offers a single shared `GEMINI.md` to avoid loading rules twice. |
| **Claude Code** | `~/.claude/CLAUDE.md` | `~/.claude/skills/` | `CLAUDE.md` | `.claude/skills/` | Uses `CLAUDE.md` and `.claude/skills/` natively. Supports `--claude-pointer` to prepend a 1-line `@AGENTS.md` pointer at the top of project `CLAUDE.md` instead of duplicating rules. |
| **Codex** | `~/.codex/AGENTS.md` | `~/.agents/skills/` | `AGENTS.md` | `.agents/skills/` | Follows the open `~/.agents/skills/` path (also checks legacy `~/.codex/skills/`). Shares one cumulative 32 KiB `AGENTS.md` chain across global, root, and nested files. |
| **Cursor** | Cursor Settings > Rules (UI) | `~/.cursor/skills/` | `AGENTS.md` | `.cursor/skills/` | Global User Rules live in Cursor's UI rather than a plain disk file (use `--print-rules` to copy them, or install per project). Cursor also scans `~/.agents/skills/`, `~/.claude/skills/`, and `~/.codex/skills/`; the installer warns on overlaps and offers automatic deduplication. |
| **Gemini CLI** | `~/.gemini/GEMINI.md` | `~/.gemini/skills/` | `GEMINI.md` | `.gemini/skills/` | Also scans `~/.agents/skills/` and `.agents/skills/`. Reads `GEMINI.md` by default unless `context.fileName` is customized in settings. |
| **T3 Code** | Provider CLI paths | Provider CLI paths | `AGENTS.md` / `CLAUDE.md` | `.agents/skills/` / `.claude/skills/` | T3 Code stores server state in `~/.t3/` and delegates rules and skills to its configured provider CLIs (Codex, Claude Code, Antigravity) and repo files. The installer prompts for your active T3 Code providers (`--t3-providers codex,claude,antigravity`). |
| **Project-local** | N/A | N/A | `AGENTS.md` | `.agents/skills/` | Portable open-standard setup for a single repository. |

## Repository Structure

```text
clean-agents/
├── README.md
├── install.sh                                       # Linux/macOS entry point (forwards --update, --doctor, etc.)
├── install.ps1                                      # Windows PowerShell entry point (maps -Update, -Doctor, etc.)
├── scripts/
│   ├── installer.py                                 # Interactive/CLI installer, --update, --doctor, --uninstall (stdlib only)
│   └── validate.py                                  # Validates frontmatter, triggers, em dashes, prefixes, budgets
├── core/
│   ├── AGENTS.base.md                               # Lean always-on core rules
│   └── snippets/                                    # Selectable footer, git, and docs-auto snippets
└── skills/
    ├── cross-review/SKILL.md                        # Strictly read-only adversarial code & plan reviewer
    ├── safeguard-transparency/SKILL.md
    ├── preflight-clarify/SKILL.md
    ├── verify-and-challenge/SKILL.md
    ├── lean-cleanup/
    │   ├── SKILL.md
    │   └── scripts/check_diff.py                    # Read-only git diff scanner (unstaged, --staged, --base <ref>)
    ├── plain-prose/
    │   ├── SKILL.md
    │   └── references/ban-list-and-examples.md
    ├── project-docs/
    │   ├── SKILL.md
    │   └── references/templates.md
    └── handoff/SKILL.md                             # Thread close-out: repo snapshot, HANDOFF.md rewrite, optional restart prompt
```

## Validation and Budgets

After editing any rule, skill, reference, doc, or script, run the zero-dependency validator:

```sh
python3 scripts/validate.py
```

It checks:
- One Skill Visibility section in the base rules with the announcement wording and a single `[SKILLS USED]` heading.
- Valid YAML frontmatter (`name` matching parent folder, non-empty `description`) on every `skills/*/SKILL.md`.
- Positive and negative trigger cues in every skill description, with a **warning** above 300 chars (eviction insurance) and a hard failure above 1,024 chars (Claude Code caps at 1,536 chars).
- Zero Unicode em dashes (`U+2014`) across all repo-authored files, including `skills/*/references/*.md` and helper scripts.
- Zero host-specific skill invocation prefixes (`/skill-name` or `$skill-name`) inside `core/`, `skills/*/SKILL.md`, and `skills/*/references/*.md`.
- Verified platform size and token budgets with exact headroom:
  - **Antigravity:** Two separate 20,000-token budgets (rules budget vs. customization budget shared by skills, subagents, workflows, and MCP tools), 24 KB (24,000 B) hard cap per rules file, 24 KB preloaded skill cap, and 800-line / 45 KiB single-read ceiling.
  - **Claude Code:** 1% context window skill listing budget (~2,000 tokens on a 200K window), 1,536-char max description cap, 200-line `CLAUDE.md` ceiling, and 500-line `SKILL.md` ceiling.
  - **Codex:** Cumulative 32 KiB (`32,768` bytes) `project_doc_max_bytes` chain across global + root + nested `AGENTS.md` files.
