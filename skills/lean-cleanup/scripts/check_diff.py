#!/usr/bin/env python3
"""Read-only git diff scanner for lean-cleanup and cross-review (stdlib only)."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple

EM_DASH = "\u2014"
HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
TEST_PATH_RE = re.compile(
    r"(?:^|/)(?:tests?|__tests__|specs?)/|(?:^|/)test_[^/]+$|[_.-](?:test|spec)\.[^/]+$",
    re.IGNORECASE,
)
PLACEHOLDER_RE = re.compile(
    r"\b(?:simulated|for demonstration|placeholder)\b|TODO:\s*implement\b",
    re.IGNORECASE,
)
BARE_EXCEPT_RE = re.compile(r"^\s*except\s*:")
BROAD_EXCEPT_PASS_RE = re.compile(r"^\s*except\s+Exception(?:\s+as\s+\w+)?\s*:\s*pass\b")
BROAD_EXCEPT_HEAD_RE = re.compile(r"^\s*except\s+Exception(?:\s+as\s+\w+)?\s*:\s*(?:#.*)?$")
PASS_LINE_RE = re.compile(r"^\s*pass\s*(?:#.*)?$")


def scan_diff_text(diff_text: str) -> List[str]:
    findings: List[str] = []
    cur_file = ""
    cur_line = 0
    pending_except: Optional[Tuple[str, int]] = None

    for raw in diff_text.splitlines():
        if raw.startswith("+++ "):
            target = raw[4:].strip()
            if target == "/dev/null":
                cur_file = ""
            elif target.startswith("b/"):
                cur_file = target[2:]
            else:
                cur_file = target
            pending_except = None
            continue
        if raw.startswith(("--- ", "diff --git ")):
            pending_except = None
            continue
        hunk = HUNK_RE.match(raw)
        if hunk:
            cur_line, pending_except = int(hunk.group(1)), None
            continue
        if not raw.startswith("+"):
            pending_except = None
            continue

        added = raw[1:]
        if pending_except and PASS_LINE_RE.match(added):
            findings.append(f"{pending_except[0]}:{pending_except[1]}: broad except Exception / pass block")
        pending_except = None

        if EM_DASH in added:
            findings.append(f"{cur_file}:{cur_line}: forbidden em dash (U+2014)")
        if "SAFEGUARD-OMITTED" in added:
            findings.append(f"{cur_file}:{cur_line}: SAFEGUARD-OMITTED marker present")
        if not TEST_PATH_RE.search(cur_file):
            match = PLACEHOLDER_RE.search(added)
            if match:
                findings.append(f"{cur_file}:{cur_line}: suspicious placeholder text ({match.group(0)!r})")
        if BARE_EXCEPT_RE.match(added):
            findings.append(f"{cur_file}:{cur_line}: bare except: block")
        elif BROAD_EXCEPT_PASS_RE.match(added):
            findings.append(f"{cur_file}:{cur_line}: broad except Exception: pass block")
        elif BROAD_EXCEPT_HEAD_RE.match(added):
            pending_except = (cur_file, cur_line)
        cur_line += 1
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Scan git diff added lines for em dashes, SAFEGUARD-OMITTED markers, "
            "placeholder text outside tests, and bare or broad except/pass blocks. "
            "Defaults to unstaged changes; pass --staged or --base <ref> for other scopes."
        )
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--staged",
        action="store_true",
        help="Inspect staged changes (git diff --cached).",
    )
    mode_group.add_argument(
        "--base",
        metavar="REF",
        help="Inspect committed branch changes against REF (git diff REF...HEAD, e.g. main or HEAD~3).",
    )
    parser.add_argument("--cwd", type=Path, default=Path.cwd(), help="Target git repository directory.")
    args = parser.parse_args()

    cmd = ["git", "diff", "-U0", "--no-color", "--src-prefix=a/", "--dst-prefix=b/"]
    if args.staged:
        cmd.append("--cached")
        scope_label = "staged diff"
    elif args.base:
        cmd.append(f"{args.base}...HEAD")
        scope_label = f"diff against {args.base}...HEAD"
    else:
        scope_label = "unstaged diff"

    proc = subprocess.run(cmd, cwd=str(args.cwd.resolve()), capture_output=True, text=True)
    if proc.returncode != 0:
        print(f"Error: git diff failed: {proc.stderr.strip()}", file=sys.stderr)
        return 2

    unique = list(dict.fromkeys(scan_diff_text(proc.stdout)))
    if unique:
        print("\n".join(unique))
        return 1
    print(f"check_diff: clean (0 red flags in {scope_label}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
