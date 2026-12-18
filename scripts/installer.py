#!/usr/bin/env python3
"""Interactive and CLI cross-agent installer/uninstaller for clean-agents.

Uses Python 3 stdlib only. Supports Linux, macOS, and Windows.
"""

from __future__ import annotations

import argparse
import errno
import json
import math
import os
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

BEGIN_MARKER = "<!-- BEGIN CLEAN-AGENTS -->"
END_MARKER = "<!-- END CLEAN-AGENTS -->"
MANAGED_SKILL_MARKER = ".clean-agents-managed"
CLAUDE_POINTER_CONTENT = "@AGENTS.md\n"
STATE_VERSION = 1

CODEX_CUMULATIVE_AGENTS_BYTES = 32 * 1024
CLAUDE_SKILL_LISTING_TOKEN_BUDGET = 2_000
CLAUDE_SKILL_DESC_WARN_LEN = 300
CLAUDE_SKILL_DESC_HARD_CAP = 1_536
DOCTOR_IGNORED_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules"}

AGENT_ORDER = [
    "antigravity",
    "claude",
    "codex",
    "cursor",
    "gemini",
    "t3code",
    "project-local",
]

AGENT_LABELS = {
    "antigravity": "Antigravity",
    "claude": "Claude Code",
    "codex": "Codex",
    "cursor": "Cursor",
    "gemini": "Gemini CLI",
    "t3code": "T3 Code",
    "project-local": "Project-local (.agents/ + AGENTS.md)",
}

T3_PROVIDER_CHOICES = ("codex", "claude", "antigravity")


@dataclass
class InstallOptions:
    agents: List[str]
    t3_providers: List[str]
    scope: str  # "global" or "project"
    project_dir: Path
    home_dir: Path
    mode: str  # "symlink" or "copy"
    fallback_copy: bool
    rule_mode: str  # "managed" or "overwrite"
    backup: bool
    skills: List[str]
    footer: str  # "always" or "triggered"
    git_policy: str  # "readonly", "strict", or "unrestricted"
    docs_auto: bool
    dedupe_skills: str  # "dedupe", "shared", or "keep"
    dedupe_rules: str  # "shared" or "keep"
    claude_pointer: bool
    dry_run: bool
    uninstall: bool
    yes: bool
    interactive: bool
    track_all_skills: bool = False
    custom_home: bool = False


@dataclass
class TargetPlan:
    rule_targets: Dict[Path, List[str]] = field(default_factory=dict)
    pointer_rule_targets: Set[Path] = field(default_factory=set)
    skill_dir_targets: Dict[Path, List[str]] = field(default_factory=dict)
    # Antigravity resolves symlinks before its workspace boundary check, so it refuses
    # skills linked into a repo outside the active workspace. Its dirs always get copies.
    copy_skill_dirs: Set[Path] = field(default_factory=set)
    notes: List[str] = field(default_factory=list)
    duplicate_skill_warnings: List[str] = field(default_factory=list)
    rule_overlap_warnings: List[str] = field(default_factory=list)


def get_repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def discover_skills(repo_root: Path) -> List[str]:
    skills_dir = repo_root / "skills"
    if not skills_dir.is_dir():
        raise FileNotFoundError(f"Skills directory not found: {skills_dir}")
    return sorted(
        p.name for p in skills_dir.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()
    )


def assemble_rules(
    repo_root: Path,
    footer: str,
    git_policy: str,
    docs_auto: bool,
) -> str:
    core_dir = repo_root / "core"
    snippets_dir = core_dir / "snippets"

    parts: List[str] = [
        (core_dir / "AGENTS.base.md").read_text(encoding="utf-8").strip(),
        (snippets_dir / f"footer-{footer}.md").read_text(encoding="utf-8").strip(),
        (snippets_dir / f"git-{git_policy}.md").read_text(encoding="utf-8").strip(),
    ]
    if docs_auto:
        parts.append((snippets_dir / "docs-auto.md").read_text(encoding="utf-8").strip())

    return "\n\n".join(parts) + "\n"


def wrap_managed_block(content: str) -> str:
    return f"{BEGIN_MARKER}\n{content.rstrip()}\n{END_MARKER}\n"


def update_managed_text(
    existing: Optional[str],
    block: str,
    prepend: bool = False,
) -> Tuple[str, str]:
    """Return (new_text, action_label) for managed-marker insertion/update."""
    if existing is None or existing == "":
        return block, "create with managed block"

    begin_count = existing.count(BEGIN_MARKER)
    end_count = existing.count(END_MARKER)
    if begin_count != end_count or begin_count > 1:
        raise ValueError(
            "Existing file has mismatched or duplicate CLEAN-AGENTS markers; fix manually before updating."
        )

    if begin_count == 1:
        start = existing.index(BEGIN_MARKER)
        end = existing.index(END_MARKER)
        if end < start:
            raise ValueError(
                "Existing file has END CLEAN-AGENTS marker before BEGIN CLEAN-AGENTS marker."
            )
        end_after = end + len(END_MARKER)
        if end_after < len(existing) and existing[end_after:end_after + 2] == "\r\n":
            end_after += 2
        elif end_after < len(existing) and existing[end_after:end_after + 1] == "\n":
            end_after += 1

        new_text = existing[:start] + block + existing[end_after:]
        action = "no change (already up to date)" if new_text == existing else "update managed block"
        return new_text, action

    if prepend:
        trimmed_top = existing.lstrip("\r\n")
        sep = "\n" if trimmed_top else ""
        return f"{block}{sep}{trimmed_top}", "prepend managed block"

    trimmed = existing.rstrip("\r\n")
    sep = "\n\n" if trimmed else ""
    return f"{trimmed}{sep}{block}", "append managed block"


def strip_managed_text(existing: str) -> Tuple[Optional[str], str]:
    """Remove managed block. Returns (remaining_text_or_None_to_delete, action)."""
    begin_count = existing.count(BEGIN_MARKER)
    end_count = existing.count(END_MARKER)
    if begin_count == 0 and end_count == 0:
        return existing, "skip (no managed block found)"
    if begin_count != 1 or end_count != 1:
        raise ValueError(
            "File has malformed or duplicate CLEAN-AGENTS markers; refusing to modify automatically."
        )

    start = existing.index(BEGIN_MARKER)
    end = existing.index(END_MARKER)
    if end < start:
        raise ValueError(
            "File has END CLEAN-AGENTS marker before BEGIN CLEAN-AGENTS marker."
        )

    end_after = end + len(END_MARKER)
    before = existing[:start].rstrip("\r\n")
    after = existing[end_after:].lstrip("\r\n")

    if before and after:
        remaining = f"{before}\n\n{after}"
        if not remaining.endswith("\n"):
            remaining += "\n"
        return remaining, "remove managed block (preserve user rules)"
    if before:
        return before + "\n", "remove managed block (preserve user rules)"
    if after:
        remaining = after if after.endswith("\n") else after + "\n"
        return remaining, "remove managed block (preserve user rules)"
    return None, "delete file (contained only managed block)"


def get_agent_paths(
    agent: str,
    scope: str,
    home: Path,
    project: Path,
    t3_providers: Sequence[str],
) -> Tuple[List[Path], List[Path], List[Path], List[Path], List[str]]:
    """Return (primary_rules, scanned_rules, primary_skill_dirs, scanned_skill_dirs, notes).

    Paths are verified against official documentation for each agent.
    """
    notes: List[str] = []

    if agent == "antigravity":
        if scope == "global":
            return (
                [home / ".gemini" / "AGENTS.md"],
                [
                    home / ".gemini" / "AGENTS.md",
                    home / ".gemini" / "GEMINI.md",
                    home / ".gemini" / "config" / "AGENTS.md",
                    home / ".gemini" / "config" / "GEMINI.md",
                ],
                [home / ".gemini" / "config" / "skills"],
                # Native agy also reads ~/.agents/skills (with ~/.gemini winning name collisions), but
                # T3 Code's Antigravity provider lists only ~/.gemini/config/skills, so shared-dir
                # consolidation must never redirect Antigravity away from its native directory.
                [home / ".gemini" / "config" / "skills"],
                notes,
            )
        return (
            [project / "AGENTS.md"],
            [project / "AGENTS.md", project / "GEMINI.md"],
            [project / ".agents" / "skills"],
            [project / ".agents" / "skills"],
            notes,
        )

    if agent == "claude":
        if scope == "global":
            return (
                [home / ".claude" / "CLAUDE.md"],
                [home / ".claude" / "CLAUDE.md"],
                [home / ".claude" / "skills"],
                [home / ".claude" / "skills"],
                notes,
            )
        return (
            [project / "CLAUDE.md"],
            [project / "CLAUDE.md"],
            [project / ".claude" / "skills"],
            [project / ".claude" / "skills"],
            notes,
        )

    if agent == "codex":
        if scope == "global":
            return (
                [home / ".codex" / "AGENTS.md"],
                [home / ".codex" / "AGENTS.md"],
                [home / ".agents" / "skills"],
                [home / ".agents" / "skills", home / ".codex" / "skills"],
                notes,
            )
        return (
            [project / "AGENTS.md"],
            [project / "AGENTS.md"],
            [project / ".agents" / "skills"],
            [project / ".agents" / "skills"],
            notes,
        )

    if agent == "cursor":
        if scope == "global":
            notes.append(
                "Cursor stores global User Rules in Cursor Settings > Rules (UI), not in a plain file on disk. "
                "Skills install to disk below; run this installer with --print-rules to copy rules into Cursor Settings, "
                "or also install at project scope for repo-level AGENTS.md."
            )
            return (
                [],
                [],
                [home / ".cursor" / "skills"],
                [
                    home / ".cursor" / "skills",
                    home / ".agents" / "skills",
                    home / ".claude" / "skills",
                    home / ".codex" / "skills",
                ],
                notes,
            )
        return (
            [project / "AGENTS.md"],
            [project / "AGENTS.md"],
            [project / ".cursor" / "skills"],
            [
                project / ".cursor" / "skills",
                project / ".agents" / "skills",
                project / ".claude" / "skills",
                project / ".codex" / "skills",
            ],
            notes,
        )

    if agent == "gemini":
        if scope == "global":
            return (
                [home / ".gemini" / "GEMINI.md"],
                [home / ".gemini" / "GEMINI.md"],
                [home / ".gemini" / "skills"],
                [home / ".gemini" / "skills", home / ".agents" / "skills"],
                notes,
            )
        notes.append(
            "Gemini CLI reads GEMINI.md by default (or AGENTS.md if context.fileName is configured in settings.json)."
        )
        return (
            [project / "GEMINI.md"],
            [project / "GEMINI.md"],
            [project / ".gemini" / "skills"],
            [project / ".gemini" / "skills", project / ".agents" / "skills"],
            notes,
        )

    if agent == "t3code":
        providers = list(t3_providers) if t3_providers else ["codex", "claude"]
        notes.append(
            "T3 Code delegates rules and skills to its configured provider CLIs and repo files "
            f"(~/.t3 stores server state/DB). Targeting selected T3 Code provider(s): {', '.join(providers)}."
        )
        p_rules: List[Path] = []
        s_rules: List[Path] = []
        p_skills: List[Path] = []
        s_skills: List[Path] = []
        for prov in providers:
            pr, sr, ps, ss, _ = get_agent_paths(prov, scope, home, project, ())
            for item in pr:
                if item not in p_rules:
                    p_rules.append(item)
            for item in sr:
                if item not in s_rules:
                    s_rules.append(item)
            for item in ps:
                if item not in p_skills:
                    p_skills.append(item)
            for item in ss:
                if item not in s_skills:
                    s_skills.append(item)
        return p_rules, s_rules, p_skills, s_skills, notes

    if agent == "project-local":
        if scope == "global":
            notes.append(
                f"Project-local (.agents/) always targets a repository directory; using project path {project}."
            )
        return (
            [project / "AGENTS.md"],
            [project / "AGENTS.md"],
            [project / ".agents" / "skills"],
            [project / ".agents" / "skills"],
            notes,
        )

    raise ValueError(f"Unsupported agent: {agent}")


def shared_skills_dir(scope: str, home: Path, project: Path) -> Path:
    return (home / ".agents" / "skills") if scope == "global" else (project / ".agents" / "skills")


def expand_effective_agents(agents: Sequence[str], t3_providers: Sequence[str]) -> List[Tuple[str, str]]:
    """Expand t3code into its underlying providers while keeping human-readable labels.

    Each concrete provider has its own independent scan paths (for example, Claude Code
    only reads ~/.claude/skills while Codex reads ~/.agents/skills), so overlap detection
    and deduplication must evaluate each concrete provider separately.
    """
    expanded: List[Tuple[str, str]] = []
    for agent in agents:
        if agent == "t3code":
            providers = list(t3_providers) if t3_providers else ["codex", "claude"]
            for prov in providers:
                expanded.append((prov, f"T3 Code ({AGENT_LABELS[prov]})"))
        else:
            expanded.append((agent, AGENT_LABELS[agent]))
    return expanded


def detect_overlaps(
    agents: Sequence[str],
    scope: str,
    home: Path,
    project: Path,
    t3_providers: Sequence[str],
    selected_skills: Sequence[str],
    planned_skill_dirs: Dict[Path, List[str]],
    planned_rule_files: Dict[Path, List[str]],
) -> Tuple[List[str], List[str]]:
    """Detect duplicate skill loading and rule overlap for selected agents."""
    skill_warnings: List[str] = []
    rule_warnings: List[str] = []

    planned_skill_set = set(planned_skill_dirs.keys())
    planned_rule_set = set(planned_rule_files.keys())

    seen_concrete: Set[str] = set()
    for concrete_agent, label in expand_effective_agents(agents, t3_providers):
        if concrete_agent in seen_concrete:
            continue
        seen_concrete.add(concrete_agent)
        _, scanned_rules, _, scanned_skills, _ = get_agent_paths(
            concrete_agent, scope, home, project, ()
        )

        # Rule overlaps (e.g., Antigravity loading both AGENTS.md and GEMINI.md in same dir)
        matching_rules = [r for r in scanned_rules if r in planned_rule_set]
        if len(matching_rules) > 1:
            joined = ", ".join(str(p) for p in matching_rules)
            rule_warnings.append(
                f"{label} loads multiple planned rule files simultaneously: {joined}"
            )

        # Skill overlaps (both planned directories and pre-existing directories on disk)
        active_dirs: List[str] = []
        for sdir in scanned_skills:
            if sdir in planned_skill_set:
                owners = ", ".join(planned_skill_dirs[sdir])
                active_dirs.append(f"{sdir} (planned for {owners})")
            elif sdir.is_dir():
                existing_hits = [
                    sk for sk in selected_skills if (sdir / sk).exists() or (sdir / sk).is_symlink()
                ]
                if existing_hits:
                    active_dirs.append(
                        f"{sdir} (already contains: {', '.join(existing_hits)})"
                    )

        if len(active_dirs) > 1:
            lines = "\n".join(f"    - {entry}" for entry in active_dirs)
            skill_warnings.append(
                f"{label} scans multiple directories with the same skills:\n{lines}"
            )

    return skill_warnings, rule_warnings


def build_plan(opts: InstallOptions) -> TargetPlan:
    plan = TargetPlan()

    # Step 1: Collect raw primary rule files and skill dirs per effective agent/provider
    raw_rules: Dict[Path, List[str]] = {}
    raw_skills: Dict[Path, List[str]] = {}
    effective = expand_effective_agents(opts.agents, opts.t3_providers)
    effective_scanned_skills: Dict[str, List[Path]] = {}
    effective_primary_skills: Dict[str, List[Path]] = {}
    seen_notes: Set[str] = set()

    # Collect top-level agent notes (including T3 Code delegation note)
    for agent in opts.agents:
        _, _, _, _, notes = get_agent_paths(
            agent, opts.scope, opts.home_dir, opts.project_dir, opts.t3_providers
        )
        for note in notes:
            if note not in seen_notes:
                seen_notes.add(note)
                plan.notes.append(note)

    for concrete_agent, label in effective:
        p_rules, _, p_skills, s_skills, notes = get_agent_paths(
            concrete_agent, opts.scope, opts.home_dir, opts.project_dir, ()
        )
        effective_scanned_skills[label] = s_skills
        effective_primary_skills[label] = p_skills
        for note in notes:
            if note not in seen_notes:
                seen_notes.add(note)
                plan.notes.append(note)
        for rf in p_rules:
            raw_rules.setdefault(rf, [])
            if label not in raw_rules[rf]:
                raw_rules[rf].append(label)
        for sd in p_skills:
            raw_skills.setdefault(sd, [])
            if label not in raw_skills[sd]:
                raw_skills[sd].append(label)

    # Step 2: Check overlaps before applying dedupe strategies (on install only)
    if not opts.uninstall:
        skill_warns, rule_warns = detect_overlaps(
            opts.agents,
            opts.scope,
            opts.home_dir,
            opts.project_dir,
            opts.t3_providers,
            opts.skills,
            raw_skills,
            raw_rules,
        )

        # Resolve rule overlaps (Antigravity + Gemini CLI reading both AGENTS.md and GEMINI.md)
        if rule_warns and opts.dedupe_rules == "shared":
            ag_labels = [label for agent, label in effective if agent == "antigravity"]
            for agents_path in list(raw_rules.keys()):
                if agents_path.name != "AGENTS.md":
                    continue
                gemini_path = agents_path.parent / "GEMINI.md"
                owners = raw_rules[agents_path]
                if gemini_path in raw_rules and owners and all(o in ag_labels for o in owners):
                    raw_rules.pop(agents_path)
                    for owner in owners:
                        if owner not in raw_rules[gemini_path]:
                            raw_rules[gemini_path].append(owner)
                    plan.notes.append(
                        f"Deduplicated rule overlap: using {gemini_path} for both Antigravity and Gemini CLI "
                        f"(skipping {agents_path})."
                    )

        # Resolve skill directory overlaps (or explicit shared-directory consolidation)
        if opts.dedupe_skills == "shared" or (skill_warns and opts.dedupe_skills == "dedupe"):
            shared_dir = shared_skills_dir(opts.scope, opts.home_dir, opts.project_dir)
            scanners_of_shared = [
                label for _, label in effective if shared_dir in effective_scanned_skills[label]
            ]
            if opts.dedupe_skills == "shared" or len(scanners_of_shared) >= 2:
                rebuilt: Dict[Path, List[str]] = {}
                skipped_native: List[Path] = []
                for _, label in effective:
                    s_skills = effective_scanned_skills[label]
                    for sd in effective_primary_skills[label]:
                        if shared_dir in s_skills and sd != shared_dir:
                            if sd not in skipped_native:
                                skipped_native.append(sd)
                            target_dir = shared_dir
                        else:
                            target_dir = sd
                        rebuilt.setdefault(target_dir, [])
                        if label not in rebuilt[target_dir]:
                            rebuilt[target_dir].append(label)
                raw_skills = rebuilt
                if skipped_native:
                    joined = ", ".join(str(p) for p in skipped_native)
                    plan.notes.append(
                        f"Deduplicated skill target: consolidated into {shared_dir} (skipped {joined})."
                    )

            if opts.dedupe_skills == "dedupe":
                # Drop any remaining native dir when every owner already scans another planned directory.
                changed = True
                while changed:
                    changed = False
                    for candidate in list(raw_skills.keys()):
                        owners = raw_skills[candidate]
                        other_dirs = set(raw_skills.keys()) - {candidate}
                        if owners and all(
                            any(od in effective_scanned_skills[owner] for od in other_dirs)
                            for owner in owners
                        ):
                            raw_skills.pop(candidate)
                            plan.notes.append(
                                f"Deduplicated skill target: skipped {candidate} because "
                                f"{', '.join(owners)} already scans another planned skill directory."
                            )
                            changed = True
                            break

        rem_skill_warns, rem_rule_warns = detect_overlaps(
            opts.agents,
            opts.scope,
            opts.home_dir,
            opts.project_dir,
            opts.t3_providers,
            opts.skills,
            raw_skills,
            raw_rules,
        )
        plan.duplicate_skill_warnings = rem_skill_warns
        plan.rule_overlap_warnings = rem_rule_warns

        if opts.claude_pointer:
            for rf in list(raw_rules.keys()):
                if rf.name != "CLAUDE.md":
                    continue
                sibling_agents = rf.parent / "AGENTS.md"
                eligible = opts.scope == "project" or sibling_agents in raw_rules or sibling_agents.is_file()
                if not eligible:
                    plan.notes.append(
                        f"Skipped @AGENTS.md pointer for {rf}: no sibling {sibling_agents} is planned or present at global scope."
                    )
                    continue
                plan.pointer_rule_targets.add(rf)
                if sibling_agents not in raw_rules and not sibling_agents.is_file():
                    raw_rules[sibling_agents] = ["Claude Code (via @AGENTS.md)"]
                plan.notes.append(
                    f"Using 1-line '@AGENTS.md' pointer at the top of {rf} instead of duplicating full rules."
                )
    else:
        for concrete_agent, label in effective:
            _, scanned_rules, _, scanned_skills, _ = get_agent_paths(
                concrete_agent, opts.scope, opts.home_dir, opts.project_dir, ()
            )
            for rf in scanned_rules:
                if rf.is_file():
                    raw_rules.setdefault(rf, [])
                    if label not in raw_rules[rf]:
                        raw_rules[rf].append(label)
            for sd in scanned_skills:
                if sd.is_dir():
                    raw_skills.setdefault(sd, [])
                    if label not in raw_skills[sd]:
                        raw_skills[sd].append(label)

        for rf in list(raw_rules.keys()):
            if rf.name == "CLAUDE.md" and rf.is_file():
                txt = rf.read_text(encoding="utf-8")
                sibling_agents = rf.parent / "AGENTS.md"
                if "@AGENTS.md" in txt and sibling_agents.is_file() and sibling_agents not in raw_rules:
                    if BEGIN_MARKER in sibling_agents.read_text(encoding="utf-8"):
                        plan.notes.append(
                            f"{rf} points to managed {sibling_agents}; run --uninstall for project-local/codex too if you want {sibling_agents} removed."
                        )

    plan.rule_targets = dict(sorted(raw_rules.items(), key=lambda kv: str(kv[0])))
    plan.skill_dir_targets = dict(sorted(raw_skills.items(), key=lambda kv: str(kv[0])))
    ag_skill_labels = {label for agent, label in effective if agent == "antigravity"}
    for sdir, owners in plan.skill_dir_targets.items():
        if opts.mode == "symlink" and not opts.uninstall and ag_skill_labels.intersection(owners):
            plan.copy_skill_dirs.add(sdir)
            plan.notes.append(
                f"Copying skills into {sdir} instead of symlinking: Antigravity refuses symlinked skills "
                "outside the active workspace. Run --update after editing skills to refresh the copies."
            )
    return plan


def is_managed_skill_target(target: Path, repo_root: Path, skill_name: str) -> bool:
    """Return True if target is a symlink or copy installed by clean-agents."""
    expected_src = (repo_root / "skills" / skill_name).resolve()
    if target.is_symlink():
        resolved: Optional[Path] = None
        try:
            resolved = target.resolve()
        except RuntimeError:
            resolved = None
        except OSError as exc:
            if exc.errno != errno.ELOOP:
                raise
        if resolved == expected_src:
            return True
        raw_link = os.readlink(target)
        return Path(raw_link).name == skill_name and "skills" in Path(raw_link).parts
    if target.is_dir():
        return (target / MANAGED_SKILL_MARKER).is_file()
    return False


def remove_path_safely(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def install_skill_copy(src: Path, dst: Path) -> None:
    if dst.exists() or dst.is_symlink():
        remove_path_safely(dst)
    shutil.copytree(src, dst)
    (dst / MANAGED_SKILL_MARKER).write_text("managed-by: clean-agents\n", encoding="utf-8")


def install_skill_symlink(src: Path, dst: Path) -> None:
    if dst.exists() or dst.is_symlink():
        remove_path_safely(dst)
    os.symlink(src, dst, target_is_directory=True)


def is_symlink_unsupported_error(exc: OSError) -> bool:
    winerror = getattr(exc, "winerror", None)
    # Windows ERROR_PRIVILEGE_NOT_HELD (1314), access denied, or unsupported FS
    unsupported_errnos = {
        errno.EPERM,
        errno.EACCES,
        getattr(errno, "EOPNOTSUPP", -1),
        getattr(errno, "ENOTSUP", -1),
        getattr(errno, "ENOSYS", -1),
    }
    return winerror in {1314, 5} or exc.errno in unsupported_errnos


def prompt_line(message: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    try:
        raw = input(f"{message}{suffix}: ").strip()
    except EOFError:
        return default
    return raw if raw else default


def prompt_yes_no(message: str, default: bool = True) -> bool:
    hint = "Y/n" if default else "y/N"
    while True:
        raw = prompt_line(f"{message} ({hint})").lower()
        if not raw:
            return default
        if raw in {"y", "yes"}:
            return True
        if raw in {"n", "no"}:
            return False
        print("Please enter y or n.")


def prompt_single_choice(title: str, choices: Sequence[Tuple[str, str]], default_idx: int = 0) -> str:
    print(f"\n{title}")
    for idx, (_, label) in enumerate(choices, start=1):
        marker = " (default)" if idx - 1 == default_idx else ""
        print(f"  {idx}. {label}{marker}")
    while True:
        raw = prompt_line("Choose an option", str(default_idx + 1))
        if raw.isdigit():
            pos = int(raw) - 1
            if 0 <= pos < len(choices):
                return choices[pos][0]
        for key, _ in choices:
            if raw.lower() == key.lower():
                return key
        print(f"Invalid choice '{raw}'. Enter a number from 1 to {len(choices)}.")


def prompt_multi_choice(
    title: str,
    choices: Sequence[Tuple[str, str]],
    default_indices: Sequence[int],
) -> List[str]:
    print(f"\n{title}")
    for idx, (_, label) in enumerate(choices, start=1):
        print(f"  {idx}. {label}")
    default_str = ",".join(str(i + 1) for i in default_indices)
    print("Enter comma-separated numbers, or 'all'.")
    while True:
        raw = prompt_line("Selection", default_str).lower()
        if raw == "all":
            return [key for key, _ in choices]
        tokens = [t.strip() for t in raw.split(",") if t.strip()]
        selected: List[str] = []
        valid = True
        for tok in tokens:
            if tok.isdigit():
                pos = int(tok) - 1
                if 0 <= pos < len(choices):
                    key = choices[pos][0]
                    if key not in selected:
                        selected.append(key)
                    continue
            matched = [key for key, _ in choices if key.lower() == tok]
            if matched:
                if matched[0] not in selected:
                    selected.append(matched[0])
            else:
                valid = False
                break
        if valid and selected:
            return selected
        print("Invalid selection. Use comma-separated numbers (e.g. 1,3) or 'all'.")


def gather_interactive_options(
    args: argparse.Namespace,
    all_skills: List[str],
    home_dir: Path,
    default_project_dir: Path,
) -> InstallOptions:
    print("=== clean-agents installer ===")
    if args.uninstall:
        print("Mode: UNINSTALL (removes managed blocks and clean-agents skills only)")
    elif args.dry_run:
        print("Mode: DRY RUN (no files will be modified)")

    # 1. Target agents
    if args.agents:
        agents = parse_csv_agents(args.agents)
    else:
        agent_choices = [(a, AGENT_LABELS[a]) for a in AGENT_ORDER]
        agents = prompt_multi_choice(
            "1. Target agents (multi-select):",
            agent_choices,
            default_indices=[0],
        )

    # T3 Code backend provider sub-choice
    t3_providers: List[str] = parse_t3_providers(args.t3_providers) if args.t3_providers else ["codex", "claude"]
    if "t3code" in agents and not args.t3_providers:
        t3_providers = prompt_multi_choice(
            "   T3 Code delegates to underlying provider CLIs. Which provider(s) do you use in T3 Code?",
            [
                ("codex", "Codex (AGENTS.md + .agents/skills)"),
                ("claude", "Claude Code (CLAUDE.md + .claude/skills)"),
                ("antigravity", "Antigravity (GEMINI.md/AGENTS.md + ~/.gemini/config/skills)"),
            ],
            default_indices=[0, 1],
        )

    # 2. Scope
    if args.scope:
        scope = args.scope
    elif agents == ["project-local"]:
        scope = "project"
        print("\n2. Scope: Project repository (required for Project-local target).")
    else:
        scope = prompt_single_choice(
            "2. Install scope:",
            [
                ("global", f"Global (user home: {home_dir})"),
                ("project", f"Project repository (current dir: {default_project_dir})"),
            ],
            default_idx=0,
        )

    project_dir = args.project_dir.resolve() if args.project_dir else default_project_dir
    if (scope == "project" or "project-local" in agents) and not args.project_dir:
        raw_proj = prompt_line("   Target project directory", str(project_dir))
        project_dir = Path(raw_proj).expanduser().resolve()

    if args.uninstall:
        if args.skills:
            skills = parse_skills_arg(args.skills, all_skills)
        else:
            skills = list(all_skills)
        return InstallOptions(
            agents=agents,
            t3_providers=t3_providers,
            scope=scope,
            project_dir=project_dir,
            home_dir=home_dir,
            mode="copy",
            fallback_copy=True,
            rule_mode="managed",
            backup=False,
            skills=skills,
            footer="always",
            git_policy="readonly",
            docs_auto=True,
            dedupe_skills="keep",
            dedupe_rules="keep",
            claude_pointer=False,
            dry_run=args.dry_run,
            uninstall=True,
            yes=args.yes,
            interactive=True,
            custom_home=args.home_dir is not None,
        )

    # 3. Install mode
    if args.mode:
        mode = args.mode
    else:
        default_mode_idx = 1 if os.name == "nt" else 0
        mode = prompt_single_choice(
            "3. Skill install mode:",
            [
                ("symlink", "Symlink (live updates from this clean-agents clone)"),
                ("copy", "Copy (standalone files; recommended on Windows without symlink privileges)"),
            ],
            default_idx=default_mode_idx,
        )

    # 4. Existing rule file handling
    if args.rule_mode:
        rule_mode = args.rule_mode
    else:
        rule_mode = prompt_single_choice(
            "4. Existing rule file handling (AGENTS.md / CLAUDE.md / GEMINI.md):",
            [
                ("managed", "Inject/update inside managed markers (preserves your existing rules)"),
                ("overwrite", "Overwrite full file contents"),
            ],
            default_idx=0,
        )

    backup = args.backup
    if rule_mode == "overwrite" and args.backup is None:
        backup = prompt_yes_no("   Create a .bak backup before overwriting existing rule files?", default=True)
    elif backup is None:
        backup = True

    # 5. Skill selection
    if args.skills:
        skills = parse_skills_arg(args.skills, all_skills)
        track_all_skills = args.skills.strip().lower() == "all"
    else:
        if prompt_yes_no(f"\n5. Install all {len(all_skills)} skills ({', '.join(all_skills)})?", default=True):
            skills = list(all_skills)
            track_all_skills = True
        else:
            skill_choices = [(s, s) for s in all_skills]
            skills = prompt_multi_choice(
                "   Select skills to install:",
                skill_choices,
                default_indices=list(range(len(all_skills))),
            )
            track_all_skills = False

    # 6. Policy toggles
    if args.footer:
        footer = args.footer
    else:
        footer = prompt_single_choice(
            "6a. Safeguard reporting footer:",
            [
                ("always", "Always-on ([SKIPPED OR INCOMPLETE] & [CHANGES MADE BECAUSE OF SAFEGUARDS] every turn)"),
                ("triggered", "Triggered-only (emit safeguard headings only when a safeguard triggers)"),
            ],
            default_idx=0,
        )

    if args.git_policy:
        git_policy = args.git_policy
    else:
        git_policy = prompt_single_choice(
            "6b. Git permission policy (destructive actions always require confirmation):",
            [
                ("readonly", "Read-only allowed, writes and GitHub operations require permission"),
                ("strict", "Strict (ask before every git command, including status/diff/log)"),
                ("unrestricted", "Unrestricted normal git (destructive actions still require confirmation)"),
            ],
            default_idx=0,
        )

    if args.docs_auto:
        docs_auto = args.docs_auto == "enabled"
    else:
        docs_auto_choice = prompt_single_choice(
            "6c. Auto project-docs onboarding and HANDOFF.md updates:",
            [
                ("enabled", "Enabled (check .agents/docs-config.md and read project docs at session start)"),
                ("manual", "Manual-only (load project-docs only when explicitly requested)"),
            ],
            default_idx=0,
        )
        docs_auto = docs_auto_choice == "enabled"

    # Pre-check overlaps interactively so user gets an explicit resolution choice
    dedupe_skills = args.dedupe_skills or "dedupe"
    dedupe_rules = args.dedupe_rules or "shared"

    probe_opts = InstallOptions(
        agents=agents,
        t3_providers=t3_providers,
        scope=scope,
        project_dir=project_dir,
        home_dir=home_dir,
        mode=mode,
        fallback_copy=args.fallback_copy,
        rule_mode=rule_mode,
        backup=backup,
        skills=skills,
        footer=footer,
        git_policy=git_policy,
        docs_auto=docs_auto,
        dedupe_skills="keep",
        dedupe_rules="keep",
        claude_pointer=False,
        dry_run=args.dry_run,
        uninstall=False,
        yes=args.yes,
        interactive=True,
    )
    probe_plan = build_plan(probe_opts)

    claude_pointer = bool(args.claude_pointer) if args.claude_pointer is not None else False
    eligible_claude_files = [
        rf for rf in probe_plan.rule_targets
        if rf.name == "CLAUDE.md"
        and (scope == "project" or (rf.parent / "AGENTS.md") in probe_plan.rule_targets or (rf.parent / "AGENTS.md").is_file())
    ]
    if eligible_claude_files and args.claude_pointer is None:
        has_sibling_agents = any(
            (rf.parent / "AGENTS.md") in probe_plan.rule_targets or (rf.parent / "AGENTS.md").is_file()
            for rf in eligible_claude_files
        )
        claude_pointer = prompt_yes_no(
            "\nUse a 1-line '@AGENTS.md' pointer at the top of CLAUDE.md instead of duplicating full rules?",
            default=has_sibling_agents,
        )

    if probe_plan.duplicate_skill_warnings and not args.dedupe_skills:
        print("\nWARNING: Duplicate skill loading detected for your selected agents:")
        for w in probe_plan.duplicate_skill_warnings:
            print(f"  {w}")
        dedupe_skills = prompt_single_choice(
            "How should overlapping skill directories be handled?",
            [
                ("dedupe", "Deduplicate automatically (skip redundant dirs when agent scans another planned dir)"),
                ("shared", "Use shared .agents/skills/ for all compatible agents"),
                ("keep", "Keep all separate native skill directories anyway"),
            ],
            default_idx=0,
        )

    if probe_plan.rule_overlap_warnings and not args.dedupe_rules:
        print("\nWARNING: Rule file overlap detected:")
        for w in probe_plan.rule_overlap_warnings:
            print(f"  {w}")
        dedupe_rules = prompt_single_choice(
            "How should overlapping rule files be handled?",
            [
                ("shared", "Write one shared GEMINI.md read by both Antigravity and Gemini CLI"),
                ("keep", "Write both AGENTS.md and GEMINI.md separately"),
            ],
            default_idx=0,
        )

    return InstallOptions(
        agents=agents,
        t3_providers=t3_providers,
        scope=scope,
        project_dir=project_dir,
        home_dir=home_dir,
        mode=mode,
        fallback_copy=args.fallback_copy,
        rule_mode=rule_mode,
        backup=backup,
        skills=skills,
        footer=footer,
        git_policy=git_policy,
        docs_auto=docs_auto,
        dedupe_skills=dedupe_skills,
        dedupe_rules=dedupe_rules,
        claude_pointer=claude_pointer,
        dry_run=args.dry_run,
        uninstall=False,
        yes=args.yes,
        interactive=True,
        track_all_skills=track_all_skills,
        custom_home=args.home_dir is not None,
    )


def parse_csv_agents(raw: str) -> List[str]:
    if raw.strip().lower() == "all":
        return list(AGENT_ORDER)
    items = [item.strip().lower() for item in raw.split(",") if item.strip()]
    invalid = [item for item in items if item not in AGENT_LABELS]
    if invalid:
        raise ValueError(
            f"Unknown agent(s): {', '.join(invalid)}. Valid choices: {', '.join(AGENT_ORDER)}"
        )
    if not items:
        raise ValueError("At least one target agent must be selected.")
    # Deduplicate preserving order
    seen: Set[str] = set()
    return [x for x in items if not (x in seen or seen.add(x))]


def parse_t3_providers(raw: str) -> List[str]:
    items = [item.strip().lower() for item in raw.split(",") if item.strip()]
    invalid = [item for item in items if item not in T3_PROVIDER_CHOICES]
    if invalid:
        raise ValueError(
            f"Unknown T3 Code provider(s): {', '.join(invalid)}. Valid choices: {', '.join(T3_PROVIDER_CHOICES)}"
        )
    if not items:
        return ["codex", "claude"]
    seen: Set[str] = set()
    return [x for x in items if not (x in seen or seen.add(x))]


def parse_skills_arg(raw: str, all_skills: List[str]) -> List[str]:
    if raw.strip().lower() == "all":
        return list(all_skills)
    if raw.strip().lower() == "none":
        return []
    items = [item.strip() for item in raw.split(",") if item.strip()]
    invalid = [item for item in items if item not in all_skills]
    if invalid:
        raise ValueError(
            f"Unknown skill(s): {', '.join(invalid)}. Valid choices: {', '.join(all_skills)}"
        )
    seen: Set[str] = set()
    return [x for x in items if not (x in seen or seen.add(x))]


def preview_rule_action(
    rule_path: Path,
    opts: InstallOptions,
    block: str,
    is_pointer: bool = False,
) -> str:
    if opts.uninstall:
        if not rule_path.is_file():
            return "skip (file not found)"
        existing = rule_path.read_text(encoding="utf-8")
        _, action = strip_managed_text(existing)
        return action

    suffix = " (@AGENTS.md pointer)" if is_pointer else ""
    if opts.rule_mode == "overwrite":
        if rule_path.is_file():
            return (
                f"overwrite{suffix} (backup to .bak first)"
                if opts.backup
                else f"overwrite{suffix} (no backup)"
            )
        return f"create file{suffix}"

    target_block = wrap_managed_block(CLAUDE_POINTER_CONTENT) if is_pointer else block
    existing = rule_path.read_text(encoding="utf-8") if rule_path.is_file() else None
    _, action = update_managed_text(existing, target_block, prepend=is_pointer)
    return f"{action}{suffix}" if suffix and not action.startswith("no change") else action


def preview_skill_action(
    skill_dir: Path,
    skill_name: str,
    repo_root: Path,
    opts: InstallOptions,
    mode: str,
) -> str:
    target = skill_dir / skill_name
    if opts.uninstall:
        if not target.exists() and not target.is_symlink():
            return "skip (not installed)"
        if is_managed_skill_target(target, repo_root, skill_name):
            kind = "symlink" if target.is_symlink() else "copied dir"
            return f"remove managed {kind}"
        return "skip (not managed by clean-agents)"

    if target.exists() or target.is_symlink():
        if is_managed_skill_target(target, repo_root, skill_name):
            return f"update via {mode}"
        return f"replace existing target via {mode} (not previously managed)"
    return f"install via {mode}"


def print_summary(
    plan: TargetPlan,
    opts: InstallOptions,
    repo_root: Path,
    assembled: str,
) -> None:
    block = wrap_managed_block(assembled)
    print("\n=== Planned Changes Summary ===")
    print(f"Action:       {'UNINSTALL' if opts.uninstall else 'INSTALL'}{' (DRY RUN)' if opts.dry_run else ''}")
    print(f"Agents:       {', '.join(AGENT_LABELS[a] for a in opts.agents)}")
    print(f"Scope:        {opts.scope}")
    if opts.scope == "project" or "project-local" in opts.agents:
        print(f"Project dir:  {opts.project_dir}")
    if not opts.uninstall:
        print(f"Skill mode:   {opts.mode}")
        print(f"Rule mode:    {opts.rule_mode}" + (" (with .bak)" if opts.rule_mode == "overwrite" and opts.backup else ""))
        print(
            f"Policies:     footer={opts.footer}, git={opts.git_policy}, "
            f"docs-auto={'enabled' if opts.docs_auto else 'manual'}"
        )
        print(f"Skills ({len(opts.skills)}):   {', '.join(opts.skills) if opts.skills else 'None'}")

    if plan.notes:
        print("\nNotes:")
        for note in plan.notes:
            print(f"  - {note}")

    if plan.rule_overlap_warnings:
        print("\nRule overlap warnings:")
        for warn in plan.rule_overlap_warnings:
            print(f"  ! {warn}")

    if plan.duplicate_skill_warnings:
        print("\nRemaining duplicate skill loading warnings:")
        for warn in plan.duplicate_skill_warnings:
            print(f"  ! {warn}")

    print("\nRule files:")
    if not plan.rule_targets:
        print("  (none)")
    else:
        for rf, owners in plan.rule_targets.items():
            is_ptr = rf in plan.pointer_rule_targets
            action = preview_rule_action(rf, opts, block, is_pointer=is_ptr)
            print(f"  - {rf}  [{', '.join(owners)}] -> {action}")

    print("\nSkill directories:")
    if not plan.skill_dir_targets or not opts.skills:
        print("  (none)")
    else:
        for sdir, owners in plan.skill_dir_targets.items():
            print(f"  - {sdir}  [{', '.join(owners)}]:")
            mode = "copy" if sdir in plan.copy_skill_dirs else opts.mode
            for sk in opts.skills:
                action = preview_skill_action(sdir, sk, repo_root, opts, mode)
                print(f"      * {sk} -> {action}")

    state_path = get_state_file_path(opts.scope, opts.home_dir, opts.project_dir, opts.custom_home)
    if opts.uninstall:
        if state_path.is_file():
            print(f"\nState file:\n  - {state_path} -> clean up saved install state")
    else:
        print(f"\nState file:\n  - {state_path} -> save install selections for --update")


def apply_plan(
    plan: TargetPlan,
    opts: InstallOptions,
    repo_root: Path,
    assembled: str,
) -> int:
    block = wrap_managed_block(assembled)
    changes = 0
    force_copy_rest = False

    # 1. Apply rule file operations
    for rf in plan.rule_targets:
        if opts.uninstall:
            if not rf.is_file():
                continue
            existing = rf.read_text(encoding="utf-8")
            remaining, action = strip_managed_text(existing)
            if action.startswith("skip"):
                print(f"  [skip] {rf}: {action}")
                continue
            if remaining is None:
                rf.unlink()
                print(f"  [deleted] {rf}: {action}")
            else:
                rf.write_text(remaining, encoding="utf-8")
                print(f"  [updated] {rf}: {action}")
            changes += 1
            continue

        rf.parent.mkdir(parents=True, exist_ok=True)
        is_ptr = rf in plan.pointer_rule_targets
        raw_content = CLAUDE_POINTER_CONTENT if is_ptr else assembled
        target_block = wrap_managed_block(CLAUDE_POINTER_CONTENT) if is_ptr else block
        if opts.rule_mode == "overwrite":
            if rf.is_file() and opts.backup:
                bak_path = rf.with_name(rf.name + ".bak")
                shutil.copy2(rf, bak_path)
                print(f"  [backup] {bak_path}")
            rf.write_text(raw_content, encoding="utf-8")
            label = "overwrite, @AGENTS.md pointer" if is_ptr else "overwrite"
            print(f"  [wrote] {rf} ({label})")
            changes += 1
        else:
            existing = rf.read_text(encoding="utf-8") if rf.is_file() else None
            new_text, action = update_managed_text(existing, target_block, prepend=is_ptr)
            if existing != new_text:
                rf.write_text(new_text, encoding="utf-8")
                suffix = ", @AGENTS.md pointer" if is_ptr else ""
                print(f"  [wrote] {rf} ({action}{suffix})")
                changes += 1
            else:
                print(f"  [ok] {rf} ({action})")

    # 2. Apply skill operations
    for sdir in plan.skill_dir_targets:
        if not opts.skills:
            continue
        if not opts.uninstall:
            sdir.mkdir(parents=True, exist_ok=True)

        for sk in opts.skills:
            src = repo_root / "skills" / sk
            dst = sdir / sk

            if opts.uninstall:
                if not dst.exists() and not dst.is_symlink():
                    continue
                if not is_managed_skill_target(dst, repo_root, sk):
                    print(f"  [skip] {dst} (not managed by clean-agents)")
                    continue
                remove_path_safely(dst)
                print(f"  [removed] {dst}")
                changes += 1
                continue

            if (dst.exists() or dst.is_symlink()) and not is_managed_skill_target(dst, repo_root, sk):
                if opts.interactive and not opts.yes:
                    if not prompt_yes_no(
                        f"Existing unmanaged skill found at {dst}. Replace it?", default=False
                    ):
                        print(f"  [skip] {dst} (kept existing unmanaged skill)")
                        continue

            use_copy = opts.mode == "copy" or force_copy_rest or sdir in plan.copy_skill_dirs
            if not use_copy:
                try:
                    install_skill_symlink(src, dst)
                    print(f"  [symlink] {dst} -> {src}")
                    changes += 1
                except OSError as exc:
                    if not is_symlink_unsupported_error(exc):
                        raise
                    if opts.fallback_copy:
                        force_copy_rest = True
                        install_skill_copy(src, dst)
                        print(f"  [copy fallback] {dst} (symlink privileges unavailable)")
                        changes += 1
                    elif opts.interactive:
                        print(
                            f"\nSymlink creation failed at {dst} ({exc}). "
                            "On Windows, enabling Developer Mode or running as Administrator allows symlinks."
                        )
                        if prompt_yes_no("Fall back to copy mode for this and remaining skills?", default=True):
                            force_copy_rest = True
                            install_skill_copy(src, dst)
                            print(f"  [copy fallback] {dst}")
                            changes += 1
                        else:
                            raise
                    else:
                        raise RuntimeError(
                            f"Symlink creation failed at {dst}: {exc}. "
                            "Re-run with --mode copy or --fallback-copy."
                        ) from exc
            else:
                install_skill_copy(src, dst)
                print(f"  [copy] {dst}")
                changes += 1

    state_path = get_state_file_path(opts.scope, opts.home_dir, opts.project_dir, opts.custom_home)
    if opts.uninstall:
        state_msg = cleanup_state_on_uninstall(state_path, opts.agents)
        if state_msg:
            print(f"  [state] {state_msg}")
            changes += 1
    else:
        save_state(state_path, opts)
        print(f"  [state] saved install selections to {state_path}")

    print(f"\nDone. Applied {changes} change(s).")
    return 0


def get_state_file_path(
    scope: str,
    home_dir: Path,
    project_dir: Path,
    custom_home: bool = False,
) -> Path:
    if scope == "project":
        return project_dir / ".agents" / "clean-agents-state.json"
    if os.name == "nt" and not custom_home and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / "clean-agents" / "state.json"
    return home_dir / ".config" / "clean-agents" / "state.json"


def save_state(state_path: Path, opts: InstallOptions) -> None:
    payload: Dict[str, Any] = {
        "version": STATE_VERSION,
        "agents": list(opts.agents),
        "t3_providers": list(opts.t3_providers),
        "scope": opts.scope,
        "project_dir": str(opts.project_dir),
        "mode": opts.mode,
        "fallback_copy": bool(opts.fallback_copy),
        "rule_mode": opts.rule_mode,
        "backup": bool(opts.backup),
        "claude_pointer": bool(opts.claude_pointer),
        "track_all_skills": bool(opts.track_all_skills),
        "skills": list(opts.skills),
        "footer": opts.footer,
        "git_policy": opts.git_policy,
        "docs_auto": bool(opts.docs_auto),
        "dedupe_skills": opts.dedupe_skills,
        "dedupe_rules": opts.dedupe_rules,
    }
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def load_state(state_path: Path) -> Dict[str, Any]:
    try:
        raw = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Failed to read saved state at {state_path}: {exc}") from exc
    if not isinstance(raw, dict) or not raw.get("agents") or raw.get("scope") not in {"global", "project"}:
        raise ValueError(
            f"Saved state at {state_path} is missing required fields ('agents', 'scope'); re-run a normal install."
        )
    return raw


def cleanup_state_on_uninstall(state_path: Path, uninstalled_agents: Sequence[str]) -> Optional[str]:
    if not state_path.is_file():
        return None
    try:
        data = load_state(state_path)
    except ValueError:
        state_path.unlink()
        return f"removed invalid state file {state_path}"

    saved_agents = [a for a in data.get("agents", []) if isinstance(a, str)]
    remaining = [a for a in saved_agents if a not in uninstalled_agents]
    if remaining:
        data["agents"] = remaining
        state_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        return f"updated {state_path} (remaining agents: {', '.join(remaining)})"

    state_path.unlink()
    # Remove empty global clean-agents config directory if we created it.
    if state_path.parent.name == "clean-agents":
        try:
            state_path.parent.rmdir()
        except OSError as exc:
            if exc.errno not in {errno.ENOTEMPTY, errno.EEXIST, errno.ENOENT}:
                raise
    return f"removed {state_path}"


def resolve_update_state_paths(
    args: argparse.Namespace,
    home_dir: Path,
    default_project_dir: Path,
    custom_home: bool,
) -> List[Path]:
    proj_dir = args.project_dir.resolve() if args.project_dir else default_project_dir
    proj_state = get_state_file_path("project", home_dir, proj_dir, custom_home)
    global_state = get_state_file_path("global", home_dir, proj_dir, custom_home)

    if args.scope == "project" or (args.project_dir is not None and args.scope != "global"):
        if proj_state.is_file():
            return [proj_state]
        print(
            f"No saved project install state found at {proj_state}.\n"
            "Run a normal interactive install first (for example: ./install.sh) to save your preferences.",
            file=sys.stderr,
        )
        return []

    if args.scope == "global":
        if global_state.is_file():
            return [global_state]
        print(
            f"No saved global install state found at {global_state}.\n"
            "Run a normal interactive install first (for example: ./install.sh) to save your preferences.",
            file=sys.stderr,
        )
        return []

    has_proj = proj_state.is_file()
    has_global = global_state.is_file()
    if not has_proj and not has_global:
        print(
            "No saved clean-agents install state found.\n"
            f"Checked:\n  - {proj_state}\n  - {global_state}\n"
            "Run a normal interactive install first (for example: ./install.sh) to save your preferences.",
            file=sys.stderr,
        )
        return []
    if has_proj and not has_global:
        return [proj_state]
    if has_global and not has_proj:
        return [global_state]

    # Both exist
    if args.yes or args.dry_run:
        print(f"Note: both global ({global_state}) and project ({proj_state}) state files exist; updating global (pass --scope project to update project state).")
        return [global_state]

    choice = prompt_single_choice(
        "Both global and project saved install states were found. Which would you like to update?",
        [
            ("global", f"Global ({global_state})"),
            ("project", f"Project ({proj_state})"),
            ("both", "Both global and project"),
        ],
        default_idx=0,
    )
    if choice == "both":
        return [global_state, proj_state]
    return [global_state] if choice == "global" else [proj_state]


def run_update(
    args: argparse.Namespace,
    repo_root: Path,
    all_skills: List[str],
    home_dir: Path,
    default_project_dir: Path,
) -> int:
    custom_home = args.home_dir is not None
    state_paths = resolve_update_state_paths(args, home_dir, default_project_dir, custom_home)
    if not state_paths:
        return 1

    for state_path in state_paths:
        data = load_state(state_path)
        scope = str(data["scope"])
        agents = parse_csv_agents(",".join(data["agents"]))
        raw_t3 = data.get("t3_providers") or ["codex", "claude"]
        t3_providers = parse_t3_providers(",".join(raw_t3))

        if scope == "project":
            # Derive project dir from state_path (<project>/.agents/clean-agents-state.json) so moved repos still work.
            project_dir = state_path.parent.parent.resolve()
        else:
            saved_proj = data.get("project_dir")
            project_dir = Path(saved_proj).resolve() if saved_proj else default_project_dir

        prev_skills = [s for s in data.get("skills", []) if isinstance(s, str)]
        track_all = bool(data.get("track_all_skills", False))
        new_skills: List[str] = []
        missing_skills: List[str] = []
        if track_all:
            active_skills = list(all_skills)
            new_skills = [s for s in active_skills if s not in prev_skills]
        else:
            active_skills = [s for s in prev_skills if s in all_skills]
            missing_skills = [s for s in prev_skills if s not in all_skills]

        opts = InstallOptions(
            agents=agents,
            t3_providers=t3_providers,
            scope=scope,
            project_dir=project_dir,
            home_dir=home_dir,
            mode=str(data.get("mode", "copy" if os.name == "nt" else "symlink")),
            fallback_copy=bool(data.get("fallback_copy", False)),
            rule_mode=str(data.get("rule_mode", "managed")),
            backup=bool(data.get("backup", True)),
            skills=active_skills,
            footer=str(data.get("footer", "always")),
            git_policy=str(data.get("git_policy", "readonly")),
            docs_auto=bool(data.get("docs_auto", True)),
            dedupe_skills=str(data.get("dedupe_skills", "dedupe")),
            dedupe_rules=str(data.get("dedupe_rules", "shared")),
            claude_pointer=bool(data.get("claude_pointer", False)),
            dry_run=args.dry_run,
            uninstall=False,
            yes=True,
            interactive=False,
            track_all_skills=track_all,
            custom_home=custom_home,
        )

        print(f"=== clean-agents update ({scope}) ===")
        print(f"Loaded state: {state_path}")
        if new_skills:
            print(f"Newly added skills to sync: {', '.join(new_skills)}")
        if missing_skills:
            print(f"Note: skipped removed skill(s) no longer in repo: {', '.join(missing_skills)}")

        assembled = assemble_rules(repo_root, opts.footer, opts.git_policy, opts.docs_auto)
        plan = build_plan(opts)
        print_summary(plan, opts, repo_root, assembled)

        if opts.dry_run:
            print("\nDry run complete. No files were changed.")
            continue

        rc = apply_plan(plan, opts, repo_root, assembled)
        if rc != 0:
            return rc

    return 0


def parse_skill_metadata(skill_md: Path) -> Tuple[str, str]:
    """Extract YAML frontmatter name and description from a SKILL.md file (stdlib only)."""
    lines = skill_md.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return skill_md.parent.name, ""

    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return skill_md.parent.name, ""

    fm_lines = lines[1:end_idx]
    data: Dict[str, str] = {}
    i = 0
    while i < len(fm_lines):
        raw = fm_lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#") or raw[0].isspace() or ":" not in raw:
            i += 1
            continue
        key, raw_val = raw.split(":", 1)
        key = key.strip()
        val = raw_val.strip()
        if val in {">", ">-", "|", "|-"}:
            style = val[0]
            block: List[str] = []
            i += 1
            while i < len(fm_lines):
                nxt = fm_lines[i]
                if not nxt.strip():
                    block.append("")
                    i += 1
                    continue
                if not nxt[0].isspace():
                    break
                block.append(nxt.strip())
                i += 1
            data[key] = " ".join(p for p in block if p) if style == ">" else "\n".join(block).strip()
            continue
        if len(val) >= 2 and val[0] == val[-1] and val[0] in {'"', "'"}:
            inner = val[1:-1]
            if val[0] == '"':
                inner = inner.replace('\\"', '"').replace("\\\\", "\\")
            else:
                inner = inner.replace("''", "'")
            data[key] = inner
        else:
            data[key] = val
        i += 1

    return data.get("name", skill_md.parent.name).strip(), data.get("description", "").strip()


def skill_copy_is_stale(copy_dir: Path, src_dir: Path) -> bool:
    """Return True if a managed skill copy no longer matches its source in the repo."""

    def files(root: Path) -> Dict[Path, Path]:
        return {
            f.relative_to(root): f
            for f in root.rglob("*")
            if f.is_file() and f.name != MANAGED_SKILL_MARKER and "__pycache__" not in f.parts
        }

    copied, source = files(copy_dir), files(src_dir)
    if copied.keys() != source.keys():
        return True
    return any(copied[rel].read_bytes() != source[rel].read_bytes() for rel in source)


def run_doctor(home_dir: Path, project_dir: Path) -> int:
    """Read-only environment audit for installed rules, skills, duplicates, and budgets."""
    issues = 0
    warnings = 0

    print("=== clean-agents doctor (read-only audit) ===")
    print(f"Home dir:    {home_dir}")
    print(f"Project dir: {project_dir}")

    # 1. Inspect installed rule files
    rule_candidates = [
        ("Antigravity global", home_dir / ".gemini" / "AGENTS.md"),
        ("Antigravity/Gemini global", home_dir / ".gemini" / "GEMINI.md"),
        ("Antigravity config global", home_dir / ".gemini" / "config" / "AGENTS.md"),
        ("Antigravity config global", home_dir / ".gemini" / "config" / "GEMINI.md"),
        ("Claude Code global", home_dir / ".claude" / "CLAUDE.md"),
        ("Codex global", home_dir / ".codex" / "AGENTS.md"),
        ("Project root", project_dir / "AGENTS.md"),
        ("Project Claude Code", project_dir / "CLAUDE.md"),
        ("Project Gemini CLI", project_dir / "GEMINI.md"),
    ]
    print("\n1. Installed rule files:")
    found_rules = False
    for label, path in rule_candidates:
        if not path.is_file():
            continue
        found_rules = True
        text = path.read_text(encoding="utf-8")
        b = len(text.encode("utf-8"))
        lc = len(text.splitlines())
        tags: List[str] = []
        if BEGIN_MARKER in text and END_MARKER in text:
            tags.append("managed")
        if "@AGENTS.md" in text and path.name == "CLAUDE.md":
            tags.append("@AGENTS.md pointer")
        tag_str = f" [{', '.join(tags)}]" if tags else ""
        print(f"  - {path} ({label}): {lc} lines, {b} B{tag_str}")
    if not found_rules:
        print("  (none found in standard global or project paths)")

    # 2. Inspect installed skill directories (symlink vs copy + broken symlinks)
    skill_dir_candidates = [
        ("Global shared", home_dir / ".agents" / "skills"),
        ("Antigravity global", home_dir / ".gemini" / "config" / "skills"),
        ("Gemini CLI global", home_dir / ".gemini" / "skills"),
        ("Claude Code global", home_dir / ".claude" / "skills"),
        ("Codex legacy global", home_dir / ".codex" / "skills"),
        ("Cursor global", home_dir / ".cursor" / "skills"),
        ("Project shared", project_dir / ".agents" / "skills"),
        ("Project Claude Code", project_dir / ".claude" / "skills"),
        ("Project Cursor", project_dir / ".cursor" / "skills"),
        ("Project Gemini CLI", project_dir / ".gemini" / "skills"),
    ]
    print("\n2. Installed skill directories:")
    repo_skills = (get_repo_root() / "skills").resolve()
    antigravity_skill_dir = home_dir / ".gemini" / "config" / "skills"
    installed_by_dir: Dict[Path, List[str]] = {}
    found_skill_dirs = False
    for label, sdir in skill_dir_candidates:
        if not sdir.is_dir():
            continue
        entries = sorted(p for p in sdir.iterdir() if p.is_dir() or p.is_symlink())
        if not entries:
            continue
        found_skill_dirs = True
        installed_by_dir[sdir] = [e.name for e in entries]
        print(f"  - {sdir} ({label}): {len(entries)} item(s)")
        for entry in entries:
            if entry.is_symlink():
                raw_target = os.readlink(entry)
                if not entry.exists():
                    print(f"      ! {entry.name}: BROKEN SYMLINK -> {raw_target}")
                    issues += 1
                elif sdir == antigravity_skill_dir and entry.resolve().parent == repo_skills:
                    print(
                        f"      ! {entry.name}: symlink -> {entry.resolve()} (Antigravity refuses symlinked "
                        "skills outside the workspace; run --update to replace with copies)"
                    )
                    warnings += 1
                else:
                    print(f"      * {entry.name}: symlink -> {entry.resolve()}")
            elif (entry / MANAGED_SKILL_MARKER).is_file():
                src_dir = repo_skills / entry.name
                if src_dir.is_dir() and skill_copy_is_stale(entry, src_dir):
                    print(f"      ! {entry.name}: STALE copy (differs from {src_dir}; run --update)")
                    warnings += 1
                else:
                    print(f"      * {entry.name}: copy (clean-agents)")
            else:
                print(f"      * {entry.name}: copy/dir (unmanaged)")
    if not found_skill_dirs:
        print("  (none found in standard global or project skill directories)")

    # 3. Duplicate skill-loading check per agent
    print("\n3. Duplicate skill-loading audit:")
    dup_found = False
    for scope_name in ("global", "project"):
        for agent in ("antigravity", "claude", "codex", "cursor", "gemini"):
            _, _, _, scanned_skills, _ = get_agent_paths(agent, scope_name, home_dir, project_dir, ())
            skill_locations: Dict[str, List[Path]] = {}
            for sdir in scanned_skills:
                for sk_name in installed_by_dir.get(sdir, []):
                    skill_locations.setdefault(sk_name, []).append(sdir)
            dups = {k: v for k, v in skill_locations.items() if len(v) > 1}
            if dups:
                dup_found = True
                warnings += 1
                dirs_involved = sorted({str(p) for paths in dups.values() for p in paths})
                names = ", ".join(sorted(dups.keys()))
                print(
                    f"  ! {AGENT_LABELS[agent]} ({scope_name}): {len(dups)} duplicate skill(s) [{names}] "
                    f"across {', '.join(dirs_involved)}"
                )
    if not dup_found:
        print("  OK: no duplicate skill loading detected across scanned agent paths.")

    # 4. Codex cumulative 32 KiB AGENTS.md chain audit
    print("\n4. Codex cumulative AGENTS.md chain (32 KiB / 32,768 B cap):")
    codex_chain: List[Path] = []
    for gpath in (home_dir / ".codex" / "AGENTS.md", home_dir / ".codex" / "AGENTS.override.md"):
        if gpath.is_file():
            codex_chain.append(gpath)
    if project_dir.is_dir():
        for candidate in sorted(project_dir.rglob("AGENTS.md")):
            rel_parts = candidate.relative_to(project_dir).parts
            if any(part in DOCTOR_IGNORED_DIRS for part in rel_parts):
                continue
            if candidate.is_file() and candidate not in codex_chain:
                codex_chain.append(candidate)

    total_codex_bytes = 0
    for cpath in codex_chain:
        b = len(cpath.read_bytes())
        total_codex_bytes += b
        print(f"  - {cpath}: {b} B")
    codex_rem = CODEX_CUMULATIVE_AGENTS_BYTES - total_codex_bytes
    codex_pct = (codex_rem / CODEX_CUMULATIVE_AGENTS_BYTES) * 100
    if total_codex_bytes > CODEX_CUMULATIVE_AGENTS_BYTES:
        print(
            f"  ! OVER LIMIT: {total_codex_bytes} / {CODEX_CUMULATIVE_AGENTS_BYTES} B "
            f"(exceeds Codex cumulative cap by {-codex_rem} B)"
        )
        issues += 1
    else:
        print(
            f"  Total: {total_codex_bytes} / {CODEX_CUMULATIVE_AGENTS_BYTES} B "
            f"(remaining headroom: {codex_rem} B, {codex_pct:.1f}%)"
        )

    # 5. Claude Code 1% skill listing budget audit (~2,000 tokens on 200K context)
    print("\n5. Claude Code 1% skill listing budget (~2,000 est. tokens on 200K context):")
    claude_dirs = [home_dir / ".claude" / "skills", project_dir / ".claude" / "skills"]
    claude_skills: Dict[str, Tuple[Path, str]] = {}
    for cdir in claude_dirs:
        if not cdir.is_dir():
            continue
        for entry in sorted(cdir.iterdir()):
            skill_md = entry / "SKILL.md"
            if skill_md.is_file():
                try:
                    sname, desc = parse_skill_metadata(skill_md)
                except OSError as exc:
                    print(f"  ! Unreadable skill file {skill_md}: {exc}")
                    warnings += 1
                    continue
                claude_skills[sname] = (skill_md, desc)

    all_installed_skills: Dict[str, Tuple[Path, str]] = {}
    for sdir in installed_by_dir:
        for entry in sorted(sdir.iterdir()):
            skill_md = entry / "SKILL.md"
            if skill_md.is_file():
                try:
                    sname, desc = parse_skill_metadata(skill_md)
                except OSError as exc:
                    print(f"  ! Unreadable skill file {skill_md}: {exc}")
                    warnings += 1
                    continue
                all_installed_skills.setdefault(sname, (skill_md, desc))

    def report_listing(label: str, items: Dict[str, Tuple[Path, str]], enforce: bool) -> None:
        nonlocal issues, warnings
        if not items:
            print(f"  - {label}: 0 skills installed")
            return
        total_bytes = 0
        over_warn: List[str] = []
        over_hard: List[str] = []
        for sname, (_, desc) in sorted(items.items()):
            total_bytes += len(f"{sname}: {desc}\n".encode("utf-8"))
            if len(desc) > CLAUDE_SKILL_DESC_HARD_CAP:
                over_hard.append(f"{sname} ({len(desc)} chars)")
            elif len(desc) > CLAUDE_SKILL_DESC_WARN_LEN:
                over_warn.append(f"{sname} ({len(desc)} chars)")
        est_tok = math.ceil(total_bytes / 4)
        rem_tok = CLAUDE_SKILL_LISTING_TOKEN_BUDGET - est_tok
        rem_pct = (rem_tok / CLAUDE_SKILL_LISTING_TOKEN_BUDGET) * 100
        status = "OVER BUDGET" if est_tok > CLAUDE_SKILL_LISTING_TOKEN_BUDGET else "OK"
        print(
            f"  - {label}: {len(items)} skill(s), {total_bytes} B (~{est_tok} / {CLAUDE_SKILL_LISTING_TOKEN_BUDGET} tok, "
            f"headroom: ~{rem_tok} tok, {rem_pct:.1f}%) [{status}]"
        )
        if enforce and est_tok > CLAUDE_SKILL_LISTING_TOKEN_BUDGET:
            issues += 1
        if over_hard:
            print(f"      ! Exceeds Claude {CLAUDE_SKILL_DESC_HARD_CAP}-char cap: {', '.join(over_hard)}")
            if enforce:
                issues += 1
        if over_warn:
            print(f"      ! Exceeds {CLAUDE_SKILL_DESC_WARN_LEN}-char recommendation: {', '.join(over_warn)}")
            if enforce:
                warnings += 1

    report_listing("Claude Code active skills (~/.claude + project .claude)", claude_skills, enforce=True)
    if len(all_installed_skills) != len(claude_skills):
        report_listing("All unique installed skills across agents", all_installed_skills, enforce=False)

    print("")
    if issues:
        print(f"Doctor finished with {issues} issue(s) and {warnings} warning(s).")
        return 1
    print(f"Doctor OK: 0 issues, {warnings} warning(s).")
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Install, audit (--doctor), or uninstall clean-agents rules and skills across coding agents."
    )
    parser.add_argument("--agents", help=f"Comma-separated targets ({','.join(AGENT_ORDER)}, or all).")
    parser.add_argument("--t3-providers", help="Comma-separated T3 Code providers (codex, claude, antigravity).")
    parser.add_argument("--scope", choices=["global", "project"], help="Install scope.")
    parser.add_argument("--project-dir", type=Path, help="Target project directory (defaults to cwd).")
    parser.add_argument("--home-dir", type=Path, help="Override home directory (defaults to current user home).")
    parser.add_argument("--mode", choices=["symlink", "copy"], help="Skill install mode.")
    parser.add_argument(
        "--fallback-copy",
        action="store_true",
        help="Automatically fall back to copy mode if symlink creation lacks OS privileges.",
    )
    parser.add_argument(
        "--rule-mode",
        choices=["managed", "overwrite"],
        help="How to write rule files: managed markers or full overwrite.",
    )
    backup_group = parser.add_mutually_exclusive_group()
    backup_group.add_argument(
        "--backup",
        dest="backup",
        action="store_true",
        default=None,
        help="Create a .bak backup before overwriting existing rule files (default).",
    )
    backup_group.add_argument(
        "--no-backup",
        dest="backup",
        action="store_false",
        help="Skip .bak backup when overwriting existing rule files.",
    )
    pointer_group = parser.add_mutually_exclusive_group()
    pointer_group.add_argument(
        "--claude-pointer",
        dest="claude_pointer",
        action="store_true",
        default=None,
        help="Write a 1-line '@AGENTS.md' pointer at the top of CLAUDE.md instead of duplicating rules.",
    )
    pointer_group.add_argument(
        "--no-claude-pointer",
        dest="claude_pointer",
        action="store_false",
        help="Write full rules into CLAUDE.md instead of an '@AGENTS.md' pointer.",
    )
    parser.add_argument("--skills", help="Comma-separated skill names, 'all', or 'none'.")
    parser.add_argument("--footer", choices=["always", "triggered"], help="Safeguard footer mode.")
    parser.add_argument(
        "--git-policy",
        choices=["readonly", "strict", "unrestricted"],
        help="Git permission policy.",
    )
    parser.add_argument(
        "--docs-auto",
        choices=["enabled", "manual"],
        help="Auto session-start project-docs and HANDOFF.md updates.",
    )
    parser.add_argument(
        "--dedupe-skills",
        choices=["dedupe", "shared", "keep"],
        help="Duplicate skill directory resolution strategy.",
    )
    parser.add_argument(
        "--dedupe-rules",
        choices=["shared", "keep"],
        help="Overlapping rule file resolution strategy.",
    )
    parser.add_argument("--update", action="store_true", help="Re-render rules and re-sync skills from saved install state.")
    parser.add_argument("--doctor", action="store_true", help="Run a read-only audit of installed paths, duplicates, and budgets.")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without modifying files.")
    parser.add_argument("--uninstall", action="store_true", help="Remove managed blocks, clean-agents skills, and saved state.")
    parser.add_argument("--print-rules", action="store_true", help="Print assembled rules to stdout and exit.")
    parser.add_argument("-y", "--yes", action="store_true", help="Skip interactive prompts and apply defaults.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    repo_root = get_repo_root()
    all_skills = discover_skills(repo_root)

    if args.print_rules:
        text = assemble_rules(
            repo_root,
            footer=args.footer or "always",
            git_policy=args.git_policy or "readonly",
            docs_auto=(args.docs_auto or "enabled") == "enabled",
        )
        sys.stdout.write(text)
        return 0

    home_dir = args.home_dir.resolve() if args.home_dir else Path.home().resolve()
    default_project_dir = Path.cwd().resolve()

    if args.doctor:
        project_dir = args.project_dir.resolve() if args.project_dir else default_project_dir
        return run_doctor(home_dir, project_dir)

    if args.update:
        return run_update(args, repo_root, all_skills, home_dir, default_project_dir)

    non_interactive = args.yes or (args.dry_run and args.agents is not None)
    if non_interactive:
        if not args.agents:
            parser.error("--agents is required when running non-interactively with --yes.")
        agents = parse_csv_agents(args.agents)
        t3_providers = parse_t3_providers(args.t3_providers) if args.t3_providers else ["codex", "claude"]
        scope = args.scope or ("project" if agents == ["project-local"] else "global")
        project_dir = args.project_dir.resolve() if args.project_dir else default_project_dir
        mode = args.mode or ("copy" if os.name == "nt" else "symlink")
        rule_mode = args.rule_mode or "managed"
        backup = True if args.backup is None else args.backup
        track_all_skills = args.skills is None or args.skills.strip().lower() == "all"
        skills = parse_skills_arg(args.skills, all_skills) if args.skills else list(all_skills)
        opts = InstallOptions(
            agents=agents,
            t3_providers=t3_providers,
            scope=scope,
            project_dir=project_dir,
            home_dir=home_dir,
            mode=mode,
            fallback_copy=args.fallback_copy,
            rule_mode=rule_mode,
            backup=backup,
            skills=skills,
            footer=args.footer or "always",
            git_policy=args.git_policy or "readonly",
            docs_auto=(args.docs_auto or "enabled") == "enabled",
            dedupe_skills=args.dedupe_skills or "dedupe",
            dedupe_rules=args.dedupe_rules or "shared",
            claude_pointer=bool(args.claude_pointer) if args.claude_pointer is not None else False,
            dry_run=args.dry_run,
            uninstall=args.uninstall,
            yes=args.yes,
            interactive=False,
            track_all_skills=track_all_skills,
            custom_home=args.home_dir is not None,
        )
    else:
        opts = gather_interactive_options(args, all_skills, home_dir, default_project_dir)

    assembled = assemble_rules(repo_root, opts.footer, opts.git_policy, opts.docs_auto)
    plan = build_plan(opts)
    print_summary(plan, opts, repo_root, assembled)

    if opts.dry_run:
        print("\nDry run complete. No files were changed.")
        return 0

    if not opts.yes:
        verb = "uninstall" if opts.uninstall else "install"
        if not prompt_yes_no(f"\nProceed with {verb}?", default=True):
            print("Aborted. No files were changed.")
            return 0

    return apply_plan(plan, opts, repo_root, assembled)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nCancelled by user.")
        sys.exit(130)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
