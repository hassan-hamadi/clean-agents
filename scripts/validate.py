#!/usr/bin/env python3
"""Zero-dependency validator for clean-agents rules, skills, references, docs, and scripts."""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

EM_DASH = "\u2014"

# Verified platform limits (see HANDOFF.md / README.md)
# Antigravity: two separate 20,000-token budgets (rules vs. customizations)
ANTIGRAVITY_RULES_TOKEN_LIMIT = 20_000
ANTIGRAVITY_CUSTOMIZATION_TOKEN_LIMIT = 20_000
ANTIGRAVITY_RULE_FILE_BYTES = 24_000          # 24 KB hard cap per rules file
ANTIGRAVITY_PRELOAD_SKILL_BYTES = 24_000      # 24 KB bottom-truncation ceiling for preloaded skill bodies
ANTIGRAVITY_SINGLE_READ_LINES = 800
ANTIGRAVITY_SINGLE_READ_BYTES = 45 * 1024     # 45 KiB

# Claude Code: 1% skill listing budget (~2,000 tokens on 200K context), description & line caps
CLAUDE_SKILL_LISTING_TOKEN_BUDGET = 2_000     # ~1% of 200K context window (skillListingBudgetFraction)
CLAUDE_SKILL_DESC_HARD_CAP = 1_536            # skillListingMaxDescChars
CLAUDE_MD_RECOMMENDED_LINES = 200
CLAUDE_SKILL_MD_RECOMMENDED_LINES = 500

# Codex: cumulative project_doc_max_bytes across global + root + nested AGENTS.md chain
CODEX_CUMULATIVE_AGENTS_BYTES = 32 * 1024     # 32 KiB (32,768 bytes)

# agentskills.io + eviction-insurance description thresholds
SKILL_NAME_MAX_LEN = 64
SKILL_DESC_WARN_LEN = 300
SKILL_DESC_HARD_LEN = 1_024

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


def validate_repo(root: Path) -> Tuple[List[str], List[str], List[str]]:
    """Run all validation checks and return (errors, warnings, report_lines)."""
    errors: List[str] = []
    warnings: List[str] = []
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

    # 2. Discover and validate skills and their references/
    skill_dirs: List[Path] = []
    if not skills_dir.is_dir():
        errors.append("Missing required skills/ directory.")
    else:
        skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir())
        if not skill_dirs:
            errors.append("No skill directories found under skills/.")

    skill_names: List[str] = []
    # (name, lines, bytes, tokens, desc_chars, meta_bytes)
    skill_stats: List[Tuple[str, int, int, int, int, int]] = []
    reference_files: List[Path] = []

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
            if len(desc) > SKILL_DESC_HARD_LEN:
                errors.append(
                    f"{rel}: description length ({len(desc)} chars) exceeds hard cap "
                    f"({SKILL_DESC_HARD_LEN} chars; Claude Code cap is {CLAUDE_SKILL_DESC_HARD_CAP})."
                )
            elif len(desc) > SKILL_DESC_WARN_LEN:
                warnings.append(
                    f"{rel}: description length ({len(desc)} chars) exceeds {SKILL_DESC_WARN_LEN}-char "
                    f"eviction-insurance recommendation (target 150 to 250 chars)."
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
                f"{rel}: size {raw_bytes} bytes exceeds Antigravity 24 KB preloaded skill cap ({ANTIGRAVITY_PRELOAD_SKILL_BYTES} bytes)."
            )
        if line_count > CLAUDE_SKILL_MD_RECOMMENDED_LINES:
            errors.append(
                f"{rel}: {line_count} lines exceeds Claude Code recommended SKILL.md ceiling ({CLAUDE_SKILL_MD_RECOMMENDED_LINES} lines)."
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
        skill_stats.append((folder_name, line_count, raw_bytes, tokens, len(desc), meta_bytes))

        refs_dir = sdir / "references"
        if refs_dir.is_dir():
            for ref_file in sorted(refs_dir.glob("*.md")):
                reference_files.append(ref_file)
                ref_txt = ref_file.read_text(encoding="utf-8")
                ref_bytes = len(ref_txt.encode("utf-8"))
                ref_lines = len(ref_txt.splitlines())
                ref_rel = ref_file.relative_to(root)
                if ref_lines > ANTIGRAVITY_SINGLE_READ_LINES:
                    errors.append(
                        f"{ref_rel}: {ref_lines} lines exceeds single-read line limit ({ANTIGRAVITY_SINGLE_READ_LINES})."
                    )
                if ref_bytes > ANTIGRAVITY_SINGLE_READ_BYTES:
                    errors.append(
                        f"{ref_rel}: {ref_bytes} bytes exceeds single-read byte limit ({ANTIGRAVITY_SINGLE_READ_BYTES})."
                    )

    # 3. Check zero em dashes across all repo-authored text files (including skills/*/references/*.md)
    repo_files = collect_repo_files(root)
    for file_path in repo_files:
        rel = file_path.relative_to(root)
        content = file_path.read_text(encoding="utf-8")
        for lineno, line in enumerate(content.splitlines(), start=1):
            if EM_DASH in line:
                errors.append(f"{rel}:{lineno}: contains forbidden em dash (U+2014).")

    # 4. Check zero host-specific skill invocation prefixes (/skill or $skill) in core/, skills/, and references/
    if skill_names:
        escaped = "|".join(re.escape(n) for n in sorted(skill_names, key=len, reverse=True))
        prefix_re = re.compile(
            rf"(?<![A-Za-z0-9_.-])([/$](?:{escaped}))(?=$|[^A-Za-z0-9_-])"
        )
        scoped_files = [
            p for p in repo_files
            if p.relative_to(root).parts[0] in {"core", "skills"} and p.suffix == ".md"
        ]
        for file_path in scoped_files:
            rel = file_path.relative_to(root)
            content = file_path.read_text(encoding="utf-8")
            for lineno, line in enumerate(content.splitlines(), start=1):
                for match in prefix_re.finditer(line):
                    errors.append(
                        f"{rel}:{lineno}: contains host-specific skill prefix '{match.group(1)}'; use plain skill name."
                    )

    # 5. Check single-read and 24 KB per-file cap on core/ files and compute worst-case assembled AGENTS.md
    core_files = sorted(core_dir.rglob("*.md")) if core_dir.is_dir() else []
    for cf in core_files:
        rel = cf.relative_to(root)
        txt = cf.read_text(encoding="utf-8")
        b = len(txt.encode("utf-8"))
        lc = len(txt.splitlines())
        if b > ANTIGRAVITY_RULE_FILE_BYTES:
            errors.append(
                f"{rel}: {b} bytes exceeds Antigravity 24 KB per-rules-file hard cap ({ANTIGRAVITY_RULE_FILE_BYTES} bytes)."
            )
        if lc > ANTIGRAVITY_SINGLE_READ_LINES:
            errors.append(f"{rel}: {lc} lines exceeds single-read limit ({ANTIGRAVITY_SINGLE_READ_LINES}).")
        if b > ANTIGRAVITY_SINGLE_READ_BYTES:
            errors.append(f"{rel}: {b} bytes exceeds single-read limit ({ANTIGRAVITY_SINGLE_READ_BYTES}).")

    def read_if_exists(path: Path) -> str:
        return path.read_text(encoding="utf-8").strip() if path.is_file() else ""

    base_text = read_if_exists(base_file)
    sections = base_text.split("\n## Skill Visibility\n")
    if len(sections) != 2:
        errors.append("core/AGENTS.base.md must contain exactly one Skill Visibility section.")
    else:
        visibility = sections[1].split("\n## ", 1)[0]
        if base_text.count("**[SKILLS USED]**") != 1 or "**[SKILLS USED]**" not in visibility:
            errors.append("core/AGENTS.base.md must define **[SKILLS USED]** once under Skill Visibility.")
        announcement = visibility.split(".", 1)[0].lower()
        for phrase in ("announce", "exact name", "activation reason"):
            if phrase not in announcement:
                errors.append(f"core/AGENTS.base.md Skill Visibility is missing '{phrase}'.")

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

    if worst_agents_bytes > ANTIGRAVITY_RULE_FILE_BYTES:
        errors.append(
            f"Worst-case assembled rules ({worst_agents_bytes} bytes) exceeds Antigravity 24 KB per-rules-file cap ({ANTIGRAVITY_RULE_FILE_BYTES} bytes)."
        )
    if worst_agents_bytes > CODEX_CUMULATIVE_AGENTS_BYTES:
        errors.append(
            f"Worst-case assembled AGENTS.md ({worst_agents_bytes} bytes) exceeds Codex cumulative 32 KiB cap ({CODEX_CUMULATIVE_AGENTS_BYTES} bytes)."
        )
    if worst_agents_lines > CLAUDE_MD_RECOMMENDED_LINES:
        errors.append(
            f"Worst-case assembled CLAUDE.md ({worst_agents_lines} lines) exceeds Claude Code recommended {CLAUDE_MD_RECOMMENDED_LINES}-line ceiling."
        )
    if worst_agents_tokens > ANTIGRAVITY_RULES_TOKEN_LIMIT:
        errors.append(
            f"Worst-case assembled rules (~{worst_agents_tokens} tokens) exceeds Antigravity 20,000-token rules budget."
        )

    total_meta_bytes = sum(item[5] for item in skill_stats)
    total_meta_tokens = estimate_tokens(total_meta_bytes)
    total_skills_bytes = sum(item[2] for item in skill_stats)
    total_skills_tokens = estimate_tokens(total_skills_bytes)

    if total_meta_tokens > CLAUDE_SKILL_LISTING_TOKEN_BUDGET:
        errors.append(
            f"Combined skill listing metadata (~{total_meta_tokens} tokens) exceeds Claude Code ~1% listing budget ({CLAUDE_SKILL_LISTING_TOKEN_BUDGET} tokens)."
        )
    if total_meta_tokens > ANTIGRAVITY_CUSTOMIZATION_TOKEN_LIMIT:
        errors.append(
            f"Skill metadata (~{total_meta_tokens} tokens) exceeds Antigravity 20,000-token customization budget."
        )
    if total_skills_tokens > ANTIGRAVITY_CUSTOMIZATION_TOKEN_LIMIT:
        errors.append(
            f"All skill bodies loaded (~{total_skills_tokens} tokens) exceeds Antigravity 20,000-token customization budget."
        )

    # 6. Build human-readable report
    report.append("=== clean-agents validation report ===")
    report.append(f"Repo root: {root}")
    report.append(
        f"Scanned text files: {len(repo_files)} | Skills: {len(skill_stats)} | Reference files: {len(reference_files)}"
    )
    report.append("")
    report.append("Core rules (worst-case assembled AGENTS.md / CLAUDE.md):")
    ag_rule_rem = ANTIGRAVITY_RULE_FILE_BYTES - worst_agents_bytes
    ag_rule_pct = (ag_rule_rem / ANTIGRAVITY_RULE_FILE_BYTES) * 100
    codex_rem = CODEX_CUMULATIVE_AGENTS_BYTES - worst_agents_bytes
    codex_pct = (codex_rem / CODEX_CUMULATIVE_AGENTS_BYTES) * 100
    claude_line_rem = CLAUDE_MD_RECOMMENDED_LINES - worst_agents_lines
    report.append(
        f"  Size: {worst_agents_bytes} bytes (~{worst_agents_tokens} est. tokens) | "
        f"Lines: {worst_agents_lines} / {CLAUDE_MD_RECOMMENDED_LINES} Claude CLAUDE.md ceiling "
        f"(headroom: {claude_line_rem} lines)"
    )
    report.append(
        f"  Antigravity per-file cap (24,000 B):   {worst_agents_bytes:5d} / {ANTIGRAVITY_RULE_FILE_BYTES} B "
        f"(headroom: {ag_rule_rem} B, {ag_rule_pct:.1f}%)"
    )
    report.append(
        f"  Codex cumulative chain cap (32 KiB):   {worst_agents_bytes:5d} / {CODEX_CUMULATIVE_AGENTS_BYTES} B "
        f"(remaining for project + nested AGENTS.md: {codex_rem} B, {codex_pct:.1f}%)"
    )

    report.append("")
    report.append("Skills (Antigravity 24,000 B preload cap | Claude Code 500-line SKILL.md cap | Desc target <=300 chars):")
    for sname, lines, sbytes, stokens, dchars, _ in skill_stats:
        rem = ANTIGRAVITY_PRELOAD_SKILL_BYTES - sbytes
        pct = (rem / ANTIGRAVITY_PRELOAD_SKILL_BYTES) * 100
        report.append(
            f"  {sname:24s} {lines:3d} lines  {sbytes:5d} B  ~{stokens:4d} tok  "
            f"desc={dchars:3d} ch  (24 KB headroom: {rem:5d} B, {pct:5.1f}%)"
        )

    if reference_files:
        report.append("")
        report.append("Skill references/ (loaded on demand only; 800-line / 45 KiB single-read cap):")
        for rf in reference_files:
            rtxt = rf.read_text(encoding="utf-8")
            rb = len(rtxt.encode("utf-8"))
            rl = len(rtxt.splitlines())
            report.append(f"  {str(rf.relative_to(root)):52s} {rl:3d} lines  {rb:5d} B")

    report.append("")
    ag_rules_tok_rem = ANTIGRAVITY_RULES_TOKEN_LIMIT - worst_agents_tokens
    ag_rules_tok_pct = (ag_rules_tok_rem / ANTIGRAVITY_RULES_TOKEN_LIMIT) * 100
    ag_cust_meta_rem = ANTIGRAVITY_CUSTOMIZATION_TOKEN_LIMIT - total_meta_tokens
    ag_cust_meta_pct = (ag_cust_meta_rem / ANTIGRAVITY_CUSTOMIZATION_TOKEN_LIMIT) * 100
    ag_cust_all_rem = ANTIGRAVITY_CUSTOMIZATION_TOKEN_LIMIT - total_skills_tokens
    ag_cust_all_pct = (ag_cust_all_rem / ANTIGRAVITY_CUSTOMIZATION_TOKEN_LIMIT) * 100
    claude_meta_rem = CLAUDE_SKILL_LISTING_TOKEN_BUDGET - total_meta_tokens
    claude_meta_pct = (claude_meta_rem / CLAUDE_SKILL_LISTING_TOKEN_BUDGET) * 100

    report.append("Platform token budgets (estimate = ceil(bytes / 4)):")
    report.append(
        f"  Antigravity rules budget (20,000 tok):          ~{worst_agents_tokens:5d} / {ANTIGRAVITY_RULES_TOKEN_LIMIT} "
        f"(headroom: ~{ag_rules_tok_rem} tok, {ag_rules_tok_pct:.1f}%)"
    )
    report.append(
        f"  Antigravity customization budget (20,000 tok):  ~{total_meta_tokens:5d} metadata / ~{total_skills_tokens:5d} all-{len(skill_stats)}-loaded "
        f"(headroom: {ag_cust_meta_pct:.1f}% / {ag_cust_all_pct:.1f}%)"
    )
    report.append(
        f"  Claude Code 1% skill listing (~2,000 tok):      ~{total_meta_tokens:5d} / {CLAUDE_SKILL_LISTING_TOKEN_BUDGET} "
        f"(headroom: ~{claude_meta_rem} tok, {claude_meta_pct:.1f}%; {total_meta_bytes} B combined)"
    )

    return errors, warnings, report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate clean-agents rules, skills, references, formatting invariants, and size budgets."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Repository root directory (defaults to parent of scripts/).",
    )
    args = parser.parse_args()

    errors, warnings, report = validate_repo(args.root.resolve())
    for line in report:
        print(line)

    if warnings:
        print("")
        print(f"WARNINGS ({len(warnings)}):")
        for warn in warnings:
            print(f"  ! {warn}")

    if errors:
        print("")
        print(f"FAILED with {len(errors)} error(s):")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("")
    print(f"PASSED: all checks succeeded with 0 errors and {len(warnings)} warning(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
