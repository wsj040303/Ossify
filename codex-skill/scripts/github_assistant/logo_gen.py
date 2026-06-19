"""AI logo & social preview image generator.

Supported backends:
    dalle    — OpenAI DALL-E 3
    gemini   — Google Gemini (Imagen)
    openai   — OpenAI image generation (DALL-E 2/3)

Usage:
    python logo_gen.py --api dalle --api-key sk-xxx \
        --project-name "Paper Finder" \
        --description "AI paper discovery and delivery pipeline" \
        --output-dir ./assets/
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
from pathlib import Path
from typing import Any


# ── prompt templates ────────────────────────────────────────────────────────

LOGO_PROMPT = """Design a minimal, modern, flat logo for an open-source software project called "{project_name}".

{description}

Requirements:
- Clean, simple shapes with NO text/letters/words in the image
- Transparent or solid dark background
- Single central symbol or abstract mark
- Uses 2-3 harmonious colors
- Professional tech-startup aesthetic
- Works at small sizes (favicon) and large sizes (hero)
- Do NOT include any text, letters, numbers, or typography

Style: {style}"""

SOCIAL_PROMPT = """Create a GitHub social preview card (1280x640) for the open-source project "{project_name}".

{description}

Requirements:
- Banner/header style with generous padding
- NO text, letters, words, or typography of any kind
- Abstract tech pattern or geometric composition
- Dark gradient or sophisticated dark theme background
- Professional developer-tool aesthetic
- Leave visual breathing room for text overlay to be added separately

Style: {style}"""

STYLES = ["gradient-geometric", "minimal-tech", "abstract-data", "network-graph", "clean-symbol"]


def _build_logo_prompt(project_name: str, description: str, style: str = "minimal-tech") -> str:
    return LOGO_PROMPT.format(project_name=project_name, description=description, style=style)


def _build_social_prompt(project_name: str, description: str, style: str = "minimal-tech") -> str:
    return SOCIAL_PROMPT.format(project_name=project_name, description=description, style=style)


# ── OpenAI / DALL-E backend ─────────────────────────────────────────────────

def generate_with_dalle(
    api_key: str,
    project_name: str,
    description: str,
    output_dir: str,
    style: str = "minimal-tech",
) -> dict[str, Any]:
    import requests

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    results: dict[str, str] = {}

    for img_type, prompt in [
        ("logo", _build_logo_prompt(project_name, description, style)),
        ("social-preview", _build_social_prompt(project_name, description, style)),
    ]:
        size = "1024x1024" if img_type == "logo" else "1792x1024"
        resp = requests.post(
            "https://api.openai.com/v1/images/generations",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": "dall-e-3",
                "prompt": prompt,
                "n": 1,
                "size": size,
                "quality": "standard",
                "response_format": "b64_json",
            },
            timeout=120,
        )
        resp.raise_for_status()
        data = resp.json()
        b64 = data["data"][0]["b64_json"]

        output_path = out / f"{img_type}.png"
        output_path.write_bytes(base64.b64decode(b64))
        results[img_type] = str(output_path)

    return results


# ── Gemini / Imagen backend ─────────────────────────────────────────────────

def generate_with_gemini(
    api_key: str,
    project_name: str,
    description: str,
    output_dir: str,
    style: str = "minimal-tech",
) -> dict[str, Any]:
    import requests

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    results: dict[str, str] = {}

    for img_type, prompt in [
        ("logo", _build_logo_prompt(project_name, description, style)),
        ("social-preview", _build_social_prompt(project_name, description, style)),
    ]:
        resp = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-001:predict?key={api_key}",
            headers={"Content-Type": "application/json"},
            json={
                "instances": [{"prompt": prompt}],
                "parameters": {
                    "sampleCount": 1,
                    "aspectRatio": "1:1" if img_type == "logo" else "16:9",
                },
            },
            timeout=120,
        )
        # Fallback to the gemini generateContent endpoint
        if resp.status_code >= 400:
            resp = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash-exp-image-generation:generateContent?key={api_key}",
                headers={"Content-Type": "application/json"},
                json={
                    "contents": [{
                        "parts": [{"text": prompt}]
                    }],
                    "generationConfig": {
                        "responseModalities": ["IMAGE", "TEXT"],
                    },
                },
                timeout=120,
            )
        resp.raise_for_status()
        data = resp.json()

        # Extract image data (Gemini response format varies — try multiple paths)
        b64_data = None
        try:
            # Try imagen format
            b64_data = data["predictions"][0]["bytesBase64Encoded"]
        except (KeyError, IndexError):
            pass
        if not b64_data:
            try:
                # Try gemini content format
                for part in data["candidates"][0]["content"]["parts"]:
                    if "inlineData" in part:
                        b64_data = part["inlineData"]["data"]
                        break
            except (KeyError, IndexError):
                pass

        if not b64_data:
            return {"error": f"Could not extract image from Gemini response for {img_type}", "raw": str(data)[:500]}

        output_path = out / f"{img_type}.png"
        output_path.write_bytes(base64.b64decode(b64_data))
        results[img_type] = str(output_path)

    return results


# ── dispatcher ──────────────────────────────────────────────────────────────

BACKENDS = {
    "dalle": generate_with_dalle,
    "openai": generate_with_dalle,
    "gemini": generate_with_gemini,
}


def generate(
    api: str,
    api_key: str,
    project_name: str,
    description: str,
    output_dir: str,
    style: str = "minimal-tech",
) -> dict[str, Any]:
    backend = BACKENDS.get(api.lower())
    if not backend:
        available = ", ".join(BACKENDS)
        return {"error": f"Unknown API '{api}'. Available: {available}"}
    return backend(api_key, project_name, description, output_dir, style)


# ── CLI ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="AI logo & social preview generator")
    parser.add_argument("--api", required=True, choices=list(BACKENDS), help="Image generation API")
    parser.add_argument("--api-key", required=True, help="API key")
    parser.add_argument("--project-name", required=True, help="Project name")
    parser.add_argument("--description", default="", help="One-line project description")
    parser.add_argument("--output-dir", default="./assets", help="Output directory (created if needed)")
    parser.add_argument("--style", choices=STYLES, default="minimal-tech", help="Visual style")
    args = parser.parse_args()

    print(f"Generating logo + social preview for '{args.project_name}' via {args.api}...")
    result = generate(
        api=args.api,
        api_key=args.api_key,
        project_name=args.project_name,
        description=args.description,
        output_dir=args.output_dir,
        style=args.style,
    )

    if "error" in result:
        print(f"❌ {result['error']}", file=sys.stderr)
        sys.exit(1)

    for img_type, path in result.items():
        print(f"✅ {img_type}: {path}")

    print("\nNext: add to README.md:")
    logo_path = result.get("logo", "")
    if logo_path:
        print(f"  <img src=\"{logo_path}\" width=\"128\" alt=\"{args.project_name} logo\">")


if __name__ == "__main__":
    main()
