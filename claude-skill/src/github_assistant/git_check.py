"""Git safety checker — validates .gitignore and detects tracked secrets.

Usage:
    python git_check.py TARGET_DIR --mode audit    # report issues
    python git_check.py TARGET_DIR --mode verify    # exit 1 if secrets found
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# ── patterns that look like secrets ─────────────────────────────────────────

SECRET_REGEXES: list[tuple[str, str]] = [
    (r'sk-[a-zA-Z0-9]{20,}', "OpenAI/LLM style API key"),
    (r'AIza[0-9A-Za-z\-_]{35}', "Google API key"),
    (r'ghp_[a-zA-Z0-9]{36}', "GitHub personal access token"),
    (r'gho_[a-zA-Z0-9]{36}', "GitHub OAuth token"),
    (r'xox[baprs]-[a-zA-Z0-9\-]{10,}', "Slack token"),
    (r'sk-[a-zA-Z0-9]{32,}', "Generic secret key"),
    (r'Bearer\s+[a-zA-Z0-9\-_=]{20,}', "Bearer token in source"),
    (r'AKIA[0-9A-Z]{16}', "AWS Access Key ID"),
    (r'eyJ[a-zA-Z0-9\-_]{10,}\.[a-zA-Z0-9\-_]{10,}\.[a-zA-Z0-9\-_]{10,}', "JWT token"),
]

# Files that should ALWAYS be gitignored
MUST_IGNORE = {
    ".env",
    ".env.local",
    ".env.production",
    "*.sqlite",
    "*.sqlite3",
    "*.db",
}

# Files that should be gitignored in most cases
SHOULD_IGNORE_DIRS = {
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "node_modules",
    ".venv",
    "venv",
    "env",
    ".tox",
    "dist",
    "build",
    ".idea",
    ".vscode",
}

SHOULD_IGNORE_FILES = {
    "*.pyc",
    "*.pyo",
    "*.log",
    ".DS_Store",
    "Thumbs.db",
}


def read_gitignore(target_dir: str) -> tuple[set[str], str]:
    """Return (set of gitignore lines, raw text)."""
    gi_path = Path(target_dir) / ".gitignore"
    if not gi_path.exists():
        return set(), ""
    text = gi_path.read_text(errors="ignore")
    lines = {line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")}
    return lines, text


def check_tracked_files(target_dir: str) -> list[dict]:
    """Find files that should be gitignored but aren't."""
    root = Path(target_dir).resolve()
    gi_lines, _ = read_gitignore(str(root))
    issues: list[dict] = []

    for dirpath, dirnames, filenames in os.walk(root):
        # Don't descend into ignored dirs
        dirnames[:] = [d for d in dirnames if d not in {".git"}]
        rel_dir = Path(dirpath).relative_to(root)

        for fname in filenames:
            if fname in MUST_IGNORE and not _is_ignored(fname, gi_lines):
                issues.append({
                    "severity": "critical",
                    "file": str(rel_dir / fname),
                    "issue": f"{fname} is not in .gitignore",
                    "fix": f"Add `{fname}` to .gitignore",
                })

    return issues


def scan_for_secrets(target_dir: str) -> list[dict]:
    """Scan tracked files for secret patterns."""
    root = Path(target_dir).resolve()
    gi_lines, _ = read_gitignore(str(root))
    hits: list[dict] = []

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in {
            ".git", "__pycache__", "node_modules", "venv", ".venv", "env",
            ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache",
        }]

        for fname in filenames:
            fpath = Path(dirpath) / fname
            rel = str(fpath.relative_to(root))

            # Skip gitignored files
            if _is_ignored(fname, gi_lines) or _is_ignored(rel, gi_lines):
                continue
            # Skip binary files
            if fpath.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".sqlite", ".sqlite3", ".db", ".bin"}:
                continue
            # Skip .example / .template files
            if ".example" in fname or ".template" in fname:
                continue

            try:
                content = fpath.read_text(errors="ignore")
            except Exception:
                continue

            for pattern, desc in SECRET_REGEXES:
                for m in re.finditer(pattern, content):
                    line_no = content[:m.start()].count("\n") + 1
                    matched = m.group(0)
                    display = matched[:15] + "***" if len(matched) > 15 else matched
                    hits.append({
                        "severity": "critical",
                        "file": rel,
                        "line": line_no,
                        "issue": f"Possible {desc} found",
                        "matched": display,
                        "fix": f"Remove the {desc.lower()} from source code and use an environment variable.",
                    })

    return hits


def verify(target_dir: str) -> tuple[bool, list[dict]]:
    """Full verify pass. Returns (is_clean, issues)."""
    root = Path(target_dir)

    # 1. .gitignore exists?
    issues: list[dict] = []
    gi_path = root / ".gitignore"
    if not gi_path.exists():
        issues.append({
            "severity": "high",
            "file": ".gitignore",
            "issue": "No .gitignore file",
            "fix": "Create .gitignore with at minimum: .env, __pycache__/, *.pyc",
        })
        return False, issues

    # 2. Check tracked but shouldn't be
    issues.extend(check_tracked_files(str(root)))

    # 3. Secret scan
    issues.extend(scan_for_secrets(str(root)))

    # 4. .gitignore coverage report
    gi_lines, _ = read_gitignore(str(root))
    coverage = _coverage_report(gi_lines)
    issues.append({
        "severity": "info",
        "file": ".gitignore",
        "issue": "Coverage report",
        "coverage": coverage,
    })

    critical = [i for i in issues if i["severity"] == "critical"]
    return len(critical) == 0, issues


def _is_ignored(name: str, gi_lines: set[str]) -> bool:
    """Very simple gitignore matcher (not full spec)."""
    for line in gi_lines:
        if line.startswith("/"):
            line = line[1:]
        if line.endswith("/"):
            line = line[:-1]
        # Exact match
        if name == line:
            return True
        # Glob: *.ext
        if line.startswith("*.") and name.endswith(line[1:]):
            return True
        # Containment
        if line in name:
            return True
        if line.endswith("/*") and name.startswith(line[:-2]):
            return True
    return False


def _coverage_report(gi_lines: set[str]) -> dict:
    """Check what standard patterns are covered."""
    covered_dirs = {d for d in SHOULD_IGNORE_DIRS if _is_ignored(d, gi_lines)}
    covered_files = {f for f in SHOULD_IGNORE_FILES if _is_ignored(f, gi_lines)}
    covered_secrets = {s for s in MUST_IGNORE if _is_ignored(s, gi_lines)}

    return {
        "build_artifacts": len(covered_dirs) / len(SHOULD_IGNORE_DIRS) if SHOULD_IGNORE_DIRS else 1.0,
        "cache_files": len(covered_files) / len(SHOULD_IGNORE_FILES) if SHOULD_IGNORE_FILES else 1.0,
        "secrets": len(covered_secrets) / len(MUST_IGNORE) if MUST_IGNORE else 1.0,
        "missing": sorted(
            list(SHOULD_IGNORE_DIRS - covered_dirs) +
            list(SHOULD_IGNORE_FILES - covered_files) +
            list(MUST_IGNORE - covered_secrets)
        ),
    }


# ── CLI ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Git safety checker")
    parser.add_argument("target", help="Path to project directory")
    parser.add_argument("--mode", choices=["audit", "verify"], default="audit")
    parser.add_argument("--format", choices=["json", "text"], default="text")
    args = parser.parse_args()

    if not Path(args.target).is_dir():
        sys.exit(f"Error: {args.target} is not a directory")

    if args.mode == "audit":
        tracked = check_tracked_files(args.target)
        secrets = scan_for_secrets(args.target)
        all_issues = tracked + secrets
        if args.format == "json":
            print(json.dumps(all_issues, indent=2, ensure_ascii=False))
        else:
            for i in all_issues:
                print(f"[{i['severity'].upper()}] {i['file']}: {i['issue']}")
                print(f"  → {i['fix']}")

    elif args.mode == "verify":
        is_clean, issues = verify(args.target)
        if args.format == "json":
            print(json.dumps({"clean": is_clean, "issues": issues}, indent=2, ensure_ascii=False))
        else:
            for i in issues:
                print(f"[{i['severity'].upper()}] {i['file']}: {i['issue']}")
            if is_clean:
                print("\n✅ Git safety check passed — no secrets exposed.")
            else:
                print("\n❌ Git safety check FAILED — resolve the above before pushing.")
        sys.exit(0 if is_clean else 1)


if __name__ == "__main__":
    main()
