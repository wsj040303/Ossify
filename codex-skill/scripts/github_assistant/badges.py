"""Badge markdown generator — produces shields.io badges for README.

Usage:
    python badges.py --license MIT --python "3.10+" --framework LangGraph

Outputs markdown badge lines to stdout.
"""

from __future__ import annotations

import argparse
import json

# ── color palette ───────────────────────────────────────────────────────────

COLORS = {
    "python": "3776AB",
    "javascript": "F7DF1E",
    "typescript": "3178C6",
    "go": "00ADD8",
    "rust": "000000",
    "java": "ED8B00",
    "swift": "F05138",

    "langgraph": "1C3C3C",
    "langchain": "1C3C3C",
    "fastapi": "009688",
    "flask": "000000",
    "django": "092E20",

    "arxiv": "B31B1B",
    "openalex": "005A9C",

    "feishu": "3370FF",
    "slack": "4A154B",
    "discord": "5865F2",
    "telegram": "26A5E4",

    "mit": "yellow",
    "apache-2.0": "D22128",
    "gpl-3.0": "BD0000",

    "openai": "412991",
    "deepseek": "4D6BFE",
    "ollama": "000000",
    "docker": "2496ED",
    "sqlite": "003B57",
    "github-actions": "2088FF",
}


def _color(key: str) -> str:
    return COLORS.get(key.lower(), "lightgrey")


def badge(label: str, message: str, color: str = "blue", *, logo: str = "", style: str = "flat") -> str:
    """Return a shields.io markdown badge string."""
    url = f"https://img.shields.io/badge/{label}-{message}-{color}?style={style}"
    logo_part = f"&logo={logo}" if logo else ""
    alt = f"{label}: {message}"
    return f"![{alt}]({url}{logo_part})"


def license_badge(license_name: str) -> str:
    mapped = license_name.lower().replace(" ", "-")
    return badge("License", license_name, _color(mapped), style="flat")


def python_badge(version: str) -> str:
    return badge("Python", version, _color("python"), logo="python")


def framework_badge(name: str) -> str:
    return badge("Framework", name, _color(name))


def delivery_badge(name: str) -> str:
    display = {"feishu": "Feishu", "slack": "Slack", "discord": "Discord", "telegram": "Telegram"}
    return badge("Delivery", display.get(name.lower(), name.title()), _color(name))


def service_badge(name: str) -> str:
    return badge("Data", name.title(), _color(name))


def build_badge_row(**kwargs) -> str:
    """Build a complete badge row from keyword arguments.

    Recognized keys: license, python, framework, delivery, services (list), custom (list of (label, message, color) tuples).
    """
    badges: list[str] = []

    if lic := kwargs.get("license"):
        badges.append(license_badge(str(lic)))
    if py := kwargs.get("python"):
        badges.append(python_badge(str(py)))
    if fw := kwargs.get("framework"):
        badges.append(framework_badge(str(fw)))
    if dl := kwargs.get("delivery"):
        badges.append(delivery_badge(str(dl)))
    for svc in kwargs.get("services") or []:
        badges.append(service_badge(str(svc)))
    for custom in kwargs.get("custom") or []:
        label, msg, col = custom if len(custom) == 3 else (custom[0], custom[1], "blue")
        badges.append(badge(str(label), str(msg), str(col)))

    return " ".join(badges)


def main():
    parser = argparse.ArgumentParser(description="Generate shields.io badge markdown")
    parser.add_argument("--license", help="License name (MIT, Apache-2.0, GPL-3.0)")
    parser.add_argument("--python", help="Python version")
    parser.add_argument("--framework", help="Framework name")
    parser.add_argument("--delivery", help="Delivery platform")
    parser.add_argument("--services", nargs="*", help="Data services (arxiv, openalex, etc.)")
    parser.add_argument("--custom", nargs="*", help="Custom badges as label:message:color")
    parser.add_argument("--format", choices=["markdown", "html", "json"], default="markdown")
    args = parser.parse_args()

    services = args.services or []
    customs = []
    for c in (args.custom or []):
        parts = c.split(":", 2)
        if len(parts) == 3:
            customs.append(tuple(parts))
        elif len(parts) == 2:
            customs.append((parts[0], parts[1], "blue"))

    badges = build_badge_row(
        license=args.license,
        python=args.python,
        framework=args.framework,
        delivery=args.delivery,
        services=services,
        custom=customs,
    )

    if args.format == "json":
        print(json.dumps({"badges": badges.split(" !["), "row": badges}, ensure_ascii=False))
    elif args.format == "html":
        for b in badges.split(") !["):
            b = b.strip()
            if not b.endswith(")"):
                b += ")"
            # Extract URL from markdown image
            import re
            m = re.search(r'\(([^)]+)\)', b)
            if m:
                print(f'<img src="{m.group(1)}" alt="">')
    else:
        print(badges)


if __name__ == "__main__":
    main()
