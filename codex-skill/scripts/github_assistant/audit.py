"""Project auditor — scans a codebase for open-source readiness issues.

Usage:
    python audit.py TARGET_DIR [--format json|text]

Output categories:
    A (red)    — Security: exposed secrets, .env tracked
    B (yellow) — Hardcoding: vendor lock, personal paths, single-platform
    C (blue)   — Missing: no README, LICENSE, .gitignore, .env.example
    D (green)  — Enhancement: magic numbers, missing interfaces, etc.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

# ── patterns ────────────────────────────────────────────────────────────────

SECRET_PATTERNS: list[tuple[str, str]] = [
    (r'sk-[a-zA-Z0-9]{20,}', "OpenAI/LLM API key pattern"),
    (r'[a-zA-Z0-9]{32,}@', "Possible embedded credential"),
    (r'Bearer\s+[a-zA-Z0-9\-_]{20,}', "Bearer token in source"),
    (r'api[_-]?key\s*=\s*["\'][^"\'$]{8,}["\']', "Hardcoded API key assignment"),
    (r'webhook[_-]?url\s*=\s*["\']https?://[^"\'$]{10,}["\']', "Hardcoded webhook URL"),
]

VENDOR_URL_PATTERNS: list[tuple[str, str, str]] = [
    (r'https?://api\.deepseek\.com', "DeepSeek API URL", "Use generic default or document that any OpenAI-compatible endpoint works"),
    (r'https?://api\.anthropic\.com', "Anthropic API URL", "Same — document OpenAI-compatible alternatives"),
    (r'https?://api\.openai\.com', "OpenAI API URL", "Document alternatives (Ollama, DeepSeek, etc.)"),
]

PERSONAL_PATH_PATTERNS: list[str] = [
    r'/Users/[a-zA-Z]+/',
    r'/home/[a-zA-Z]+/',
    r'C:\\Users\\[a-zA-Z]+\\',
]

SINGLE_PLATFORM_INDICATORS: list[tuple[str, str]] = [
    ("feishu", "Only Feishu/Lark delivery supported — consider a delivery abstraction"),
    ("slack", "Only Slack delivery supported"),
    ("discord", "Only Discord delivery supported"),
    ("wecom", "Only WeCom delivery supported"),
    ("telegram", "Only Telegram delivery supported"),
]

# ── file classification ─────────────────────────────────────────────────────

CODE_EXTS = {".py", ".js", ".ts", ".go", ".rs", ".java", ".rb", ".php", ".c", ".cpp", ".h", ".swift", ".kt", ".sh", ".bash", ".zsh"}
CONFIG_EXTS = {".yaml", ".yml", ".toml", ".json", ".ini", ".cfg", ".env", ".example"}
DOC_EXTS = {".md", ".rst", ".txt", ".adoc"}
IGNORE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".woff", ".woff2", ".ttf", ".eot", ".mp4", ".mov"}


def classify_file(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in CODE_EXTS:
        return "code"
    if ext in CONFIG_EXTS:
        return "config"
    if ext in DOC_EXTS:
        return "doc"
    if ext in IGNORE_EXTS:
        return "binary"
    if path.name in ("LICENSE", "COPYING", "Makefile", "Dockerfile", "CMakeLists.txt"):
        return "config"
    if path.name.startswith("."):
        return "config"
    return "other"


# ── main audit ──────────────────────────────────────────────────────────────

def audit(target_dir: str) -> dict[str, Any]:
    root = Path(target_dir).resolve()
    if not root.is_dir():
        sys.exit(f"Error: {target_dir} is not a directory")

    findings: list[dict[str, Any]] = []

    # ── Walk files ──────────────────────────────────────────────────────
    all_files: list[Path] = []
    tracked_secrets: list[Path] = []

    for dirpath, dirnames, filenames in os.walk(root):
        # Skip virtualenvs, node_modules, .git, __pycache__
        dirnames[:] = [d for d in dirnames if d not in {
            ".git", "__pycache__", "node_modules", "venv", ".venv",
            "env", ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache",
            "dist", "build", "target",
        }]
        for fname in filenames:
            fpath = Path(dirpath) / fname
            all_files.append(fpath)

    rel_paths = [f.relative_to(root) for f in all_files]
    rel_strs = {str(p) for p in rel_paths}

    # ── A: Security ─────────────────────────────────────────────────────
    issues_a: list[dict] = []

    # A1: .env tracked
    env_files = [p for p in rel_paths if p.name in (".env", ".env.local", ".env.production")]
    gitignore_path = root / ".gitignore"
    gitignore_lines: set[str] = set()
    if gitignore_path.exists():
        gitignore_lines = set(gitignore_path.read_text(errors="ignore").splitlines())

    for ef in env_files:
        if str(ef) not in gitignore_lines and f".env" not in gitignore_lines and ".env" not in gitignore_lines:
            issues_a.append({
                "category": "A",
                "severity": "critical",
                "title": ".env file tracked by git",
                "file": str(ef),
                "detail": f"{ef} exists but .gitignore does not exclude it. API keys and webhook URLs will leak.",
                "fix": "Add `.env` to .gitignore",
            })

    # A2: Secret patterns in tracked code
    for fpath in all_files:
        cat = classify_file(fpath)
        if cat in ("binary",):
            continue
        try:
            content = fpath.read_text(errors="ignore")
        except Exception:
            continue
        for pattern, desc in SECRET_PATTERNS:
            matches = list(re.finditer(pattern, content, re.IGNORECASE))
            for m in matches:
                # Heuristic: skip if inside a comment or .env.example
                rel = str(fpath.relative_to(root))
                if rel.endswith(".example") or rel.endswith(".template"):
                    continue
                line = content[:m.start()].count("\n") + 1
                matched_text = m.group(0)
                # Redact the actual secret
                display = matched_text[:12] + "***" if len(matched_text) > 12 else "***"
                issues_a.append({
                    "category": "A",
                    "severity": "critical" if "webhook" in desc.lower() else "high",
                    "title": f"Possible secret: {desc}",
                    "file": rel,
                    "line": line,
                    "detail": f"Matched pattern: {display}",
                    "fix": f"Remove hardcoded {desc.lower()} from source; use env vars or a config file excluded from git.",
                })

    # A3: .gitignore missing entirely
    if not gitignore_path.exists():
        issues_a.append({
            "category": "A",
            "severity": "high",
            "title": "No .gitignore file",
            "file": ".gitignore (missing)",
            "detail": "Without .gitignore, secrets, build artifacts, and OS files may be committed accidentally.",
            "fix": "Generate a .gitignore from template.",
        })

    findings.extend(issues_a)

    # ── B: Hardcoding / single-user ─────────────────────────────────────
    issues_b: list[dict] = []

    for fpath in all_files:
        cat = classify_file(fpath)
        if cat not in ("code", "config"):
            continue
        try:
            content = fpath.read_text(errors="ignore")
        except Exception:
            continue
        rel = str(fpath.relative_to(root))

        # B1: Vendor API URLs
        for pattern, vendor, suggestion in VENDOR_URL_PATTERNS:
            if re.search(pattern, content):
                issues_b.append({
                    "category": "B",
                    "severity": "medium",
                    "title": f"Hardcoded {vendor}",
                    "file": rel,
                    "detail": f"Default config points to {vendor}. This locks out users of other providers.",
                    "fix": suggestion,
                })

        # B2: Personal filesystem paths
        for ppat in PERSONAL_PATH_PATTERNS:
            for m in re.finditer(ppat, content):
                issues_b.append({
                    "category": "B",
                    "severity": "medium",
                    "title": "Personal filesystem path",
                    "file": rel,
                    "detail": f"Found: {m.group(0)}... — this won't exist on anyone else's machine.",
                    "fix": "Replace with relative paths or configurable base directory.",
                })

        # B3: Single platform check (only in delivery/send modules)
        if "delivery" in rel.lower() or "send" in rel.lower() or "notify" in rel.lower():
            platform_count = 0
            for pname, _ in SINGLE_PLATFORM_INDICATORS:
                if re.search(rf"\b{pname}\b", content, re.IGNORECASE):
                    platform_count += 1
            if platform_count == 1:
                # Check if there's an abstraction
                has_abstract = bool(re.search(r'(class|protocol|interface|ABC|abstract)\s+\w*(Delivery|Channel|Sender|Notifier)', content))
                if not has_abstract:
                    issues_b.append({
                        "category": "B",
                        "severity": "low",
                        "title": "Single-platform delivery with no abstraction",
                        "file": rel,
                        "detail": "Only one delivery platform detected and no abstract interface. Contributors can't easily add new platforms.",
                        "fix": "Define a DeliveryChannel protocol/ABC and make the current platform one implementation.",
                    })

    findings.extend(issues_b)

    # ── C: Missing essentials ──────────────────────────────────────────
    issues_c: list[dict] = []

    essential_files = {
        "README.md": "Project is undiscoverable without a README",
        "LICENSE": "No license means nobody can legally use your code",
        ".gitignore": "Risk of committing secrets and artifacts",
    }

    for fname, reason in essential_files.items():
        if fname not in rel_strs:
            issues_c.append({
                "category": "C",
                "severity": "high" if fname != ".gitignore" else "medium",
                "title": f"Missing {fname}",
                "file": fname,
                "detail": reason,
                "fix": f"Generate {fname}",
            })

    # .env.example
    has_env = any(p.name.startswith(".env") for p in rel_paths)
    has_env_example = ".env.example" in rel_strs
    if has_env and not has_env_example:
        issues_c.append({
            "category": "C",
            "severity": "medium",
            "title": "Missing .env.example",
            "file": ".env.example",
            "detail": "Project uses .env but has no .env.example — new users won't know what to configure.",
            "fix": "Generate .env.example documenting all required env vars.",
        })

    # CONTRIBUTING.md
    if "CONTRIBUTING.md" not in rel_strs:
        issues_c.append({
            "category": "C",
            "severity": "low",
            "title": "Missing CONTRIBUTING.md",
            "file": "CONTRIBUTING.md",
            "detail": "No guidance for potential contributors.",
            "fix": "Generate CONTRIBUTING.md from template.",
        })

    findings.extend(issues_c)

    # ── Summary ────────────────────────────────────────────────────────
    summary = {
        "target": str(root),
        "total_files": len(all_files),
        "findings_count": len(findings),
        "by_category": {
            "A_security": len(issues_a),
            "B_hardcoding": len(issues_b),
            "C_missing": len(issues_c),
        },
    }

    # ── Detect tech stack for badges ────────────────────────────────────
    tech = _detect_tech(root, rel_strs)

    return {
        "summary": summary,
        "findings": findings,
        "tech_stack": tech,
    }


def _detect_tech(root: Path, rel_strs: set[str]) -> dict[str, Any]:
    """Guess the tech stack for badge generation."""
    tech: dict[str, Any] = {"language": None, "framework": None, "platforms": [], "services": []}

    # Python
    if "requirements.txt" in rel_strs or "pyproject.toml" in rel_strs or "setup.py" in rel_strs:
        tech["language"] = "python"

        # Read deps if possible
        deps_text = ""
        req_path = root / "requirements.txt"
        if req_path.exists():
            deps_text = req_path.read_text(errors="ignore").lower()
        toml_path = root / "pyproject.toml"
        if toml_path.exists():
            deps_text += "\n" + toml_path.read_text(errors="ignore").lower()

        if "langgraph" in deps_text:
            tech["framework"] = "langgraph"
        elif "langchain" in deps_text:
            tech["framework"] = "langchain"
        elif "fastapi" in deps_text:
            tech["framework"] = "fastapi"
        elif "flask" in deps_text:
            tech["framework"] = "flask"
        elif "django" in deps_text:
            tech["framework"] = "django"

        if "arxiv" in deps_text:
            tech["services"].append("arxiv")
        if "openai" in deps_text:
            tech["services"].append("openai")
        if "deepseek" in deps_text:
            tech["services"].append("deepseek")

    # JS/TS
    if "package.json" in rel_strs:
        tech["language"] = tech["language"] or "javascript"

    # Go
    if "go.mod" in rel_strs:
        tech["language"] = "go"

    # Delivery platforms
    for fname in rel_strs:
        fname_l = fname.lower()
        if "feishu" in fname_l:
            tech["platforms"].append("feishu")
        if "slack" in fname_l:
            tech["platforms"].append("slack")
        if "discord" in fname_l:
            tech["platforms"].append("discord")

    return tech


# ── CLI ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Audit a project for open-source readiness")
    parser.add_argument("target", help="Path to project directory")
    parser.add_argument("--format", choices=["json", "text"], default="text")
    parser.add_argument("--severity", choices=["A", "B", "C", "all"], default="all")
    args = parser.parse_args()

    result = audit(args.target)

    if args.format == "json":
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return

    # Text output
    print(f"\n🔍 Ossify Audit — {result['summary']['target']}")
    print(f"   {result['summary']['total_files']} files scanned")
    print(f"   {result['summary']['findings_count']} findings")
    print()

    _print_section("🔴 Security Risks (A)", result["findings"], "A", args.severity)
    _print_section("🟡 Hardcoding Issues (B)", result["findings"], "B", args.severity)
    _print_section("🔵 Missing Files (C)", result["findings"], "C", args.severity)
    _print_section("🟢 Enhancement Suggestions (D)", result["findings"], "D", args.severity)

    print(f"\n{'─'*60}")
    print("Tech stack detected:", json.dumps(result.get("tech_stack", {}), ensure_ascii=False))
    print()


def _print_section(title: str, findings: list[dict], cat: str, filter_sev: str):
    items = [f for f in findings if f["category"] == cat]
    if filter_sev != "all":
        items = [f for f in items if f["severity"] == filter_sev]
    if not items:
        return
    print(f"\n{title} ({len(items)}):")
    for f in items:
        print(f"  [{f['severity'].upper()}] {f['title']}")
        print(f"    File: {f['file']}")
        print(f"    {f['detail']}")
        print(f"    → {f['fix']}")
        print()


if __name__ == "__main__":
    main()
