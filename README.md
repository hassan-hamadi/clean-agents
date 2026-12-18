# clean-agents

A modular, cross-agent kit of always-on rules (`AGENTS.md`) and six reusable skills (`SKILL.md`), paired with a zero-dependency interactive installer and validator.

It targets recurring coding-agent failure modes across Antigravity, Claude Code, Codex, Cursor, Gemini CLI, and T3 Code:
- Silent safeguard skips, weakened behavior, or fake working stubs.
- Bad assumptions on vague or loosely structured prompts.
- Obvious AI writing patterns (including em dashes and filler prose).
- Drive-by edits, dead code, premature abstractions, and silent error swallowing.
- Overconfident claims made from memory, sycophantic flipping under pushback, and weakened test assertions.
- Lost reasoning and repeated setup questions across sessions.

## Architecture

`clean-agents` splits guidance into two layers so always-on rules stay small while detailed procedures load only when needed:

1. **Always-on rules (`core/AGENTS.base.md` + policy snippets):** Core guardrails composed from a small base file and selectable snippets for safeguard reporting, git permissions, and automatic doc checks. Worst-case combined size is ~5 KiB (~1,260 estimated tokens), leaving wide headroom under Codex (32 KiB) and Antigravity (20,000-token) limits.
2. **Six modular skills (`skills/*/SKILL.md`):** Tool-agnostic `agentskills.io` modules loaded on demand via YAML frontmatter triggers (with both positive and negative triggers to limit misfires).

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

Both wrappers resolve the cloned `clean-agents` directory from their own script path while keeping your current directory as the default target for project-scoped installs. If you select **Symlink** mode, keep the cloned `clean-agents` directory in place so future `git pull` updates apply live; pick **Copy** mode for standalone files or Windows setups without symlink privileges.

### Common Commands

Run these from inside your cloned `clean-agents` directory (or via `./clean-agents/install.sh` / `.\clean-agents\install.ps1`):

```sh
# Preview exact target paths without modifying any files
./install.sh --dry-run

# Non-interactive install example (Codex + Claude Code, global scope)
./install.sh --agents codex,claude --scope global --mode symlink --rule-mode managed --yes

# Print assembled rules to stdout (useful for pasting into Cursor Settings > Rules)
./install.sh --print-rules --footer always --git-policy readonly --docs-auto enabled

# Cleanly remove managed rule blocks and clean-agents skills (preserves user rules and custom skills)
./install.sh --uninstall
```

## Installer Options

The interactive installer prompts for six decisions and prints an explicit pre-apply summary of every target path before writing anything:

1. **Target agents (multi-select):** Antigravity, Claude Code, Codex, Cursor, Gemini CLI, T3 Code, and Project-local (`.agents/`).
2. **Scope:** Global (user home) or Project repository.
3. **Skill install mode:** Symlink (live updates) or Copy (standalone files; graceful fallback/prompt if Windows lacks symlink privileges).
4. **Existing rule file handling:** Inject/update inside managed markers (`<!-- BEGIN CLEAN-AGENTS -->` ... `<!-- END CLEAN-AGENTS -->`) so your own rules stay intact, or Overwrite (with optional `.bak` backup).
5. **Skill selection:** All 6 skills or individual toggles.
6. **Policy toggles:**
   - **Safeguard footer:** Always-on (default; ends responses with `[SKIPPED OR INCOMPLETE]` strictly for safeguard omissions and `[CHANGES MADE BECAUSE OF SAFEGUARDS]`) vs. Triggered-only.
   - **Git policy:** Read-only allowed / writes require permission (default) vs. Strict (ask before every git command) vs. Unrestricted normal git. Destructive actions (`rm -rf`, force pushes, hard resets, database drops, edits outside workspace) always require explicit confirmation under every mode.
   - **Auto project-docs & `HANDOFF.md`:** Enabled (default; checks `.agents/docs-config.md` and active repo docs at session start) vs. Manual-only.

## Included Skills

| Skill | What it prevents | When it triggers |
|---|---|---|
| `safeguard-transparency` | Silent skips, altered existing code, fake working stubs | Any time a safeguard restricts or alters a task; enforces untouched existing files, `SAFEGUARD-OMITTED` fail-fast stubs, and exact path/symbol reporting |
| `preflight-clarify` | Bad assumptions and wasted turns on vague prompts | Braindumps, ambiguous specs, or architectural trade-offs; summarizes goal, file touches, assumptions, and asks 1 to 4 focused questions before editing |
| `verify-and-challenge` | Stale claims, sycophantic flipping, weakened tests | Before asserting uncertain facts, after non-trivial edits, or under user pushback; checks local files or current docs, tests real entry points, and runs an adversarial self-check |
| `lean-cleanup` | Dead code, drive-by edits, silent error swallowing | After substantial or messy edits; audits diffs with read-only git, removes unused code and broad catch-all handlers, and re-verifies behavior |
| `plain-prose` | AI writing slop, em dashes, bloated explanations | Explanations, comments, UI copy, CLI messages, and docs; concrete bad-vs-good examples, with explicit exemptions for verbatim quotes, logs, and code syntax |
| `project-docs` | Unreadable docs, bloated handoffs, repeated setup questions | One-time `.agents/docs-config.md` onboarding, human-first `README.md`/`PLAN.md` standards, and rewrite-in-place reasoning-first `HANDOFF.md` updates (~150-line soft cap) |

## Supported Agents and Discovery Paths

The installer uses verified global and project paths and warns before writing when selected agents scan overlapping directories:

| Target | Global rules | Global skills | Project rules | Project skills | Notes |
|---|---|---|---|---|---|
| **Antigravity** | `~/.gemini/AGENTS.md` | `~/.gemini/config/skills/` | `AGENTS.md` | `.agents/skills/` | Also reads `~/.gemini/GEMINI.md` and `~/.agents/skills/`. If paired with Gemini CLI, the installer offers a single shared `GEMINI.md` to avoid loading rules twice. |
| **Claude Code** | `~/.claude/CLAUDE.md` | `~/.claude/skills/` | `CLAUDE.md` | `.claude/skills/` | Uses `CLAUDE.md` and `.claude/skills/` natively. |
| **Codex** | `~/.codex/AGENTS.md` | `~/.agents/skills/` | `AGENTS.md` | `.agents/skills/` | Follows the open `~/.agents/skills/` path (Codex also checks legacy `~/.codex/skills/`). |
| **Cursor** | Cursor Settings > Rules (UI) | `~/.cursor/skills/` | `AGENTS.md` | `.cursor/skills/` | Global User Rules live in Cursor's UI rather than a plain disk file (use `--print-rules` to copy them, or install per project). Cursor also scans `~/.agents/skills/`, `~/.claude/skills/`, and `~/.codex/skills/`; the installer warns on overlaps and offers automatic deduplication. |
| **Gemini CLI** | `~/.gemini/GEMINI.md` | `~/.gemini/skills/` | `GEMINI.md` | `.gemini/skills/` | Also scans `~/.agents/skills/` and `.agents/skills/`. Reads `GEMINI.md` by default unless `context.fileName` is customized in settings. |
| **T3 Code** | Provider CLI paths | Provider CLI paths | `AGENTS.md` / `CLAUDE.md` | `.agents/skills/` / `.claude/skills/` | T3 Code stores server state in `~/.t3/` and delegates rules and skills to its configured provider CLIs (Codex, Claude Code) and repo files. The installer prompts for your active T3 Code providers (`--t3-providers codex,claude`). |
| **Project-local** | N/A | N/A | `AGENTS.md` | `.agents/skills/` | Portable open-standard setup for a single repository. |

## Repository Structure

```text
clean-agents/
├── README.md
├── install.sh                   # Linux/macOS entry point
├── install.ps1                  # Windows PowerShell entry point
├── scripts/
│   ├── installer.py             # Interactive & CLI installer/uninstaller (stdlib only)
│   └── validate.py              # Validates frontmatter, triggers, em dashes, prefixes, budgets
├── core/
│   ├── AGENTS.base.md           # Lean always-on core rules
│   └── snippets/                # Selectable footer, git, and docs-auto snippets
└── skills/
    ├── safeguard-transparency/SKILL.md
    ├── preflight-clarify/SKILL.md
    ├── verify-and-challenge/SKILL.md
    ├── lean-cleanup/SKILL.md
    ├── plain-prose/SKILL.md
    └── project-docs/SKILL.md
```

## Validation

After editing any rule, skill, doc, or script, run the zero-dependency validator:

```sh
python3 scripts/validate.py
```

It checks:
- Valid YAML frontmatter (`name` matching parent folder, non-empty `description`) on every `skills/*/SKILL.md`.
- Presence of both positive and negative trigger cues in every skill description.
- Zero Unicode em dashes (`U+2014`) across all repo-authored files.
- Zero host-specific skill invocation prefixes (`/skill-name` or `$skill-name`) inside `core/` and `skills/`.
- Line counts, byte sizes, and estimated token totals against Antigravity (20,000-token total ceiling, 24 KB per preloaded skill, 800 lines / 45 KiB single read) and Codex (32 KiB combined `AGENTS.md`) budgets, printing exact headroom.
