#!/usr/bin/env python3
"""Zero-dependency validator for clean-agents rules, skills, docs, and scripts."""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

EM_DASH = "\u2014"

# Platform limits documented in HANDOFF.md and PLAN.md
ANTIGRAVITY_TOTAL_TOKEN_LIMIT = 20_000
ANTIGRAVITY_PRELOAD_SKILL_BYTES = 24 * 1024  # 24 KB
ANTIGRAVITY_SINGLE_READ_LINES = 800
ANTIGRAVITY_SINGLE_READ_BYTES = 45 * 1024    # 45 KiB
CODEX_COMBINED_AGENTS_BYTES = 32 * 1024      # 32 KiB
SKILL_NAME_MAX_LEN = 64
SKILL_DESC_MAX_LEN = 1024

SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
POSITIVE_TRIGGER_RE = re.compile(
    r"\b(?:use|load|run|invoke|apply)\s+(?:when|whenever|before|after|for|if|to)\b",
    re.IGNORECASE,
)
NEGATIVE_TRIGGER_RE = re.compile(
    r"\b(?:do\s+not|don't|never)\s+(?:use|apply|rewrite|trigger|run|load)\b",
    re.IGNORECASE,
)

TEXT_EXTENSIONS = {".md", ".py", ".sh", ".ps1"}
IGNORED_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules"}


def estimate_tokens(byte_count: int) -> int:
    """Conservative byte-based token estimate (~4 bytes per token)."""
    return math.ceil(byte_count / 4)


def parse_frontmatter(text: str) -> Tuple[Dict[str, str], List[str]]:
    """Parse YAML frontmatter at the top of a SKILL.md file using stdlib only."""
    errors: List[str] = []
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, ["Missing opening YAML frontmatter delimiter ('---') on line 1."]

    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, ["Missing closing YAML frontmatter delimiter ('---')."]

    fm_lines = lines[1:end_idx]
    data: Dict[str, str] = {}
    i = 0
    while i < len(fm_lines):
        raw_line = fm_lines[i]
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue

        if raw_line[0].isspace():
            errors.append(f"Unexpected indentation on frontmatter line {i + 2}: {raw_line!r}")
            i += 1
            continue

        if ":" not in raw_line:
            errors.append(f"Invalid YAML frontmatter line {i + 2} (missing ':'): {raw_line!r}")
            i += 1
            continue

        key, raw_val = raw_line.split(":", 1)
        key = key.strip()
        val = raw_val.strip()

        if not key:
            errors.append(f"Empty YAML key on frontmatter line {i + 2}.")
            i += 1
            continue

        if val in {">", ">-", "|", "|-"}:
            block_style = val[0]
            block_lines: List[str] = []
            i += 1
            base_indent = None
            while i < len(fm_lines):
                nxt = fm_lines[i]
                if not nxt.strip():
                    block_lines.append("")
                    i += 1
                    continue
                indent = len(nxt) - len(nxt.lstrip(" "))
                if indent == 0:
                    break
                if base_indent is None:
                    base_indent = indent
                block_lines.append(nxt[min(indent, base_indent):])
                i += 1
            if block_style == ">":
                joined = " ".join(part.strip() for part in block_lines if part.strip())
            else:
                joined = "\n".join(block_lines).strip()
            data[key] = joined
            continue

        if len(val) >= 2 and val[0] == val[-1] and val[0] in {'"', "'"}:
            quote = val[0]
            inner = val[1:-1]
            if quote == '"':
                inner = inner.replace('\\"', '"').replace("\\\\", "\\")
            else:
                inner = inner.replace("''", "'")
            data[key] = inner
        else:
            data[key] = val
        i += 1

    return data, errors


def collect_repo_files(root: Path) -> List[Path]:
    """Return sorted repo-authored text files to scan for formatting invariants."""
    files: List[Path] = []
    for path in sorted(root.rglob("*")):
        if any(part in IGNORED_DIRS for part in path.relative_to(root).parts):
            continue
        if path.is_file() and path.suffix in TEXT_EXTENSIONS:
            files.append(path)
    return files


def validate_repo(root: Path) -> Tuple[List[str], List[str]]:
    """Run all validation checks and return (errors, report_lines)."""
    errors: List[str] = []
    report: List[str] = []

    core_dir = root / "core"
    snippets_dir = core_dir / "snippets"
    skills_dir = root / "skills"

    # 1. Check required core files
    base_file = core_dir / "AGENTS.base.md"
    if not base_file.is_file():
        errors.append(f"Missing required base rules file: {base_file.relative_to(root)}")

    expected_snippets = [
        "footer-always.md",
        "footer-triggered.md",
        "git-readonly.md",
        "git-strict.md",
        "git-unrestricted.md",
        "docs-auto.md",
    ]
    for snip_name in expected_snippets:
        snip_path = snippets_dir / snip_name
        if not snip_path.is_file():
            errors.append(f"Missing required policy snippet: {snip_path.relative_to(root)}")

    # 2. Discover and validate skills
    skill_dirs: List[Path] = []
    if not skills_dir.is_dir():
        errors.append("Missing required skills/ directory.")
    else:
        skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir())
        if not skill_dirs:
            errors.append("No skill directories found under skills/.")

    skill_names: List[str] = []
    skill_stats: List[Tuple[str, int, int, int, int]] = []  # (name, lines, bytes, tokens, meta_bytes)

    for sdir in skill_dirs:
        folder_name = sdir.name
        if folder_name not in skill_names:
            skill_names.append(folder_name)
        skill_file = sdir / "SKILL.md"
        rel = skill_file.relative_to(root)
        if not skill_file.is_file():
            errors.append(f"Skill directory '{folder_name}' is missing SKILL.md.")
            continue

        text = skill_file.read_text(encoding="utf-8")
        raw_bytes = len(text.encode("utf-8"))
        line_count = len(text.splitlines())
        tokens = estimate_tokens(raw_bytes)

        fm, fm_errors = parse_frontmatter(text)
        for err in fm_errors:
            errors.append(f"{rel}: {err}")

        name = fm.get("name", "").strip()
        desc = fm.get("description", "").strip()

        if not name:
            errors.append(f"{rel}: frontmatter missing required 'name' field.")
        else:
            if name != folder_name:
                errors.append(
                    f"{rel}: frontmatter name '{name}' does not match parent folder '{folder_name}'."
                )
            if not SKILL_NAME_RE.match(name) or len(name) > SKILL_NAME_MAX_LEN:
                errors.append(
                    f"{rel}: frontmatter name '{name}' must be lowercase alphanumeric/hyphens (<= {SKILL_NAME_MAX_LEN} chars)."
                )
            if name not in skill_names:
                skill_names.append(name)

        if not desc:
            errors.append(f"{rel}: frontmatter missing required 'description' field.")
        else:
            if len(desc) > SKILL_DESC_MAX_LEN:
                errors.append(
                    f"{rel}: description length ({len(desc)} chars) exceeds {SKILL_DESC_MAX_LEN} chars."
                )
            if not POSITIVE_TRIGGER_RE.search(desc):
                errors.append(
                    f"{rel}: description lacks a clear positive trigger cue (e.g. 'Use when...')."
                )
            if not NEGATIVE_TRIGGER_RE.search(desc):
                errors.append(
                    f"{rel}: description lacks an explicit negative trigger cue (e.g. 'Do NOT use...')."
                )

        if raw_bytes > ANTIGRAVITY_PRELOAD_SKILL_BYTES:
            errors.append(
                f"{rel}: size {raw_bytes} bytes exceeds Antigravity preloaded skill limit ({ANTIGRAVITY_PRELOAD_SKILL_BYTES} bytes)."
            )
        if line_count > ANTIGRAVITY_SINGLE_READ_LINES:
            errors.append(
                f"{rel}: {line_count} lines exceeds Antigravity single-read line limit ({ANTIGRAVITY_SINGLE_READ_LINES})."
            )
        if raw_bytes > ANTIGRAVITY_SINGLE_READ_BYTES:
            errors.append(
                f"{rel}: {raw_bytes} bytes exceeds Antigravity single-read byte limit ({ANTIGRAVITY_SINGLE_READ_BYTES})."
            )

        meta_bytes = len(f"{name}: {desc}\n".encode("utf-8"))
        skill_stats.append((folder_name, line_count, raw_bytes, tokens, meta_bytes))

    # 3. Check zero em dashes across all repo-authored text files
    repo_files = collect_repo_files(root)
    for file_path in repo_files:
        rel = file_path.relative_to(root)
        content = file_path.read_text(encoding="utf-8")
        for lineno, line in enumerate(content.splitlines(), start=1):
            if EM_DASH in line:
                errors.append(f"{rel}:{lineno}: contains forbidden em dash (U+2014).")

    # 4. Check zero host-specific skill invocation prefixes (/skill or $skill) in core/ and skills/
    # Negative lookbehind avoids false positives on paths like skills/plain-prose/SKILL.md.
    if skill_names:
        escaped = "|".join(re.escape(n) for n in sorted(skill_names, key=len, reverse=True))
        prefix_re = re.compile(
            rf"(?<![A-Za-z0-9_.-])([/$](?:{escaped}))(?=$|[^A-Za-z0-9_-])"
        )
        scoped_files = [
            p for p in repo_files
            if p.relative_to(root).parts[0] in {"core", "skills"}
        ]
        for file_path in scoped_files:
            rel = file_path.relative_to(root)
            content = file_path.read_text(encoding="utf-8")
            for lineno, line in enumerate(content.splitlines(), start=1):
                for match in prefix_re.finditer(line):
                    errors.append(
                        f"{rel}:{lineno}: contains host-specific skill prefix '{match.group(1)}'; use plain skill name."
                    )

    # 5. Check single-read ceiling on core/ files and compute worst-case assembled AGENTS.md
    core_files = sorted(core_dir.rglob("*.md")) if core_dir.is_dir() else []
    for cf in core_files:
        rel = cf.relative_to(root)
        txt = cf.read_text(encoding="utf-8")
        b = len(txt.encode("utf-8"))
        lc = len(txt.splitlines())
        if lc > ANTIGRAVITY_SINGLE_READ_LINES:
            errors.append(f"{rel}: {lc} lines exceeds single-read limit ({ANTIGRAVITY_SINGLE_READ_LINES}).")
        if b > ANTIGRAVITY_SINGLE_READ_BYTES:
            errors.append(f"{rel}: {b} bytes exceeds single-read limit ({ANTIGRAVITY_SINGLE_READ_BYTES}).")

    def read_if_exists(path: Path) -> str:
        return path.read_text(encoding="utf-8").strip() if path.is_file() else ""

    base_text = read_if_exists(base_file)
    footer_candidates = [
        read_if_exists(snippets_dir / "footer-always.md"),
        read_if_exists(snippets_dir / "footer-triggered.md"),
    ]
    git_candidates = [
        read_if_exists(snippets_dir / "git-readonly.md"),
        read_if_exists(snippets_dir / "git-strict.md"),
        read_if_exists(snippets_dir / "git-unrestricted.md"),
    ]
    docs_text = read_if_exists(snippets_dir / "docs-auto.md")

    max_footer = max(footer_candidates, key=lambda s: len(s.encode("utf-8")), default="")
    max_git = max(git_candidates, key=lambda s: len(s.encode("utf-8")), default="")

    worst_parts = [p for p in [base_text, max_footer, max_git, docs_text] if p]
    worst_agents = "\n\n".join(worst_parts) + ("\n" if worst_parts else "")
    worst_agents_bytes = len(worst_agents.encode("utf-8"))
    worst_agents_lines = len(worst_agents.splitlines())
    worst_agents_tokens = estimate_tokens(worst_agents_bytes)

    if worst_agents_bytes > CODEX_COMBINED_AGENTS_BYTES:
        errors.append(
            f"Worst-case assembled AGENTS.md ({worst_agents_bytes} bytes) exceeds Codex 32 KiB limit ({CODEX_COMBINED_AGENTS_BYTES} bytes)."
        )

    total_meta_bytes = sum(item[4] for item in skill_stats)
    total_skills_bytes = sum(item[2] for item in skill_stats)
    always_on_tokens = estimate_tokens(worst_agents_bytes + total_meta_bytes)
    all_loaded_tokens = estimate_tokens(worst_agents_bytes + total_skills_bytes)

    if always_on_tokens > ANTIGRAVITY_TOTAL_TOKEN_LIMIT:
        errors.append(
            f"Always-on rules + skill metadata (~{always_on_tokens} tokens) exceeds Antigravity 20,000-token ceiling."
        )
    if all_loaded_tokens > ANTIGRAVITY_TOTAL_TOKEN_LIMIT:
        errors.append(
            f"Worst-case rules + all skills loaded (~{all_loaded_tokens} tokens) exceeds Antigravity 20,000-token ceiling."
        )

    # 6. Build human-readable report
    report.append("=== clean-agents validation report ===")
    report.append(f"Repo root: {root}")
    report.append(f"Scanned text files: {len(repo_files)} | Skills found: {len(skill_stats)}")
    report.append("")
    report.append("Core rules (worst-case assembled AGENTS.md):")
    codex_rem = CODEX_COMBINED_AGENTS_BYTES - worst_agents_bytes
    codex_pct = (codex_rem / CODEX_COMBINED_AGENTS_BYTES) * 100
    report.append(
        f"  Lines: {worst_agents_lines:4d} / {ANTIGRAVITY_SINGLE_READ_LINES} | "
        f"Bytes: {worst_agents_bytes:6d} / {CODEX_COMBINED_AGENTS_BYTES} (Codex 32 KiB headroom: {codex_rem} bytes, {codex_pct:.1f}%) | "
        f"Est tokens: ~{worst_agents_tokens}"
    )
    report.append("")
    report.append("Skills (Antigravity limits: 24 KB preload, 800 lines / 45 KiB single read):")
    for sname, lines, sbytes, stokens, _ in skill_stats:
        rem = ANTIGRAVITY_PRELOAD_SKILL_BYTES - sbytes
        pct = (rem / ANTIGRAVITY_PRELOAD_SKILL_BYTES) * 100
        report.append(
            f"  {sname:24s} {lines:3d} lines  {sbytes:6d} bytes  ~{stokens:4d} tokens  "
            f"(24 KB headroom: {rem:5d} bytes, {pct:5.1f}%)"
        )

    report.append("")
    always_rem = ANTIGRAVITY_TOTAL_TOKEN_LIMIT - always_on_tokens
    always_pct = (always_rem / ANTIGRAVITY_TOTAL_TOKEN_LIMIT) * 100
    all_rem = ANTIGRAVITY_TOTAL_TOKEN_LIMIT - all_loaded_tokens
    all_pct = (all_rem / ANTIGRAVITY_TOTAL_TOKEN_LIMIT) * 100
    report.append("Antigravity 20,000-token metadata/rules ceiling (token estimate = ceil(bytes / 4)):")
    report.append(
        f"  Always-on (AGENTS.md + skill metadata):  ~{always_on_tokens:5d} / {ANTIGRAVITY_TOTAL_TOKEN_LIMIT} "
        f"(headroom: ~{always_rem} tokens, {always_pct:.1f}%)"
    )
    report.append(
        f"  Worst-case (AGENTS.md + all 6 skills):   ~{all_loaded_tokens:5d} / {ANTIGRAVITY_TOTAL_TOKEN_LIMIT} "
        f"(headroom: ~{all_rem} tokens, {all_pct:.1f}%)"
    )

    return errors, report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate clean-agents rules, skills, formatting invariants, and size budgets."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Repository root directory (defaults to parent of scripts/).",
    )
    args = parser.parse_args()

    errors, report = validate_repo(args.root.resolve())
    for line in report:
        print(line)

    if errors:
        print("")
        print(f"FAILED with {len(errors)} error(s):")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("")
    print("PASSED: all checks succeeded with 0 errors.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
