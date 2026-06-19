# Contributing to Ossify

## Repository Layout

This repository contains two maintained skill variants:

- `claude-skill/` — Claude Code version
- `codex-skill/` — Codex version

Shared repository-level docs live in the root directory.

## Development Setup

```bash
git clone https://github.com/wsj040303/Ossify.git
cd Ossify
python3 -m venv venv
source venv/bin/activate
pip install -r codex-skill/requirements.txt
```

## Contribution Scope

Typical contribution areas include:

- improving audit rules
- improving README / LICENSE / `.gitignore` templates
- extending logo generation backends
- refining the Claude or Codex skill workflow
- improving release-readiness heuristics

## Code Style

- Python: PEP 8, 4-space indentation, type hints on public functions where practical
- Claude skill file: keep `claude-skill/ossify.md` procedural and phase-based
- Codex skill file: keep `codex-skill/SKILL.md` concise, structured, and aligned with Codex skill conventions

## Updating the Audit Logic

Update:

- `claude-skill/src/github_assistant/audit.py`
- `codex-skill/scripts/github_assistant/audit.py`

Keep the logic aligned between the two variants unless there is a platform-specific reason to diverge.

## Updating Templates

Update the corresponding template sets in:

- `claude-skill/templates/`
- `codex-skill/assets/templates/`

If the same template change should apply to both variants, keep them synchronized.

## Pull Requests

1. Create a branch from `main`
2. Explain whether the change affects Claude version, Codex version, or both
3. Test the relevant Python helper scripts
4. Update root documentation if repository structure or installation changes

## Questions

Open an issue with:

- the target platform
- expected behavior
- actual behavior
- example repository or minimal reproduction when possible
