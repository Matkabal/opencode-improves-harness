"""Offline safety and structural checks for the consolidation repository."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORBIDDEN_SUFFIXES = {".gguf", ".safetensors", ".db", ".sqlite", ".wal", ".zip", ".tar", ".gz", ".exe", ".dll"}
FORBIDDEN_PARTS = {"node_modules", "sessions", "ledgers", "state", "cache", "__pycache__"}
SECRET_PATTERNS = [
    # High-confidence public token prefixes.  Generic words such as "token"
    # occur legitimately in parser and fixture code and are not secrets alone.
    re.compile(r"(?i)(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,})"),
    re.compile(r"(?i)(?:api[_-]?key|authorization|password|secret)\s*[:=]\s*[\"'](?!\$\{(?:REDACTED_REQUIRED|[A-Z0-9_]+)\})[^\"']{20,}[\"']"),
]
REQUIRED = [
    "README.md", "SECURITY.md", "VERSION", "config/opencode/opencode.sanitized.json",
    "config/bonsai/models.sanitized.ini", "agents/AGENTS.installed.md",
    "scripts/historical/opencode_team_fix.py", "scripts/historical/opencode_team_terminal_fix.py",
    "manifests/source-inventory.json", "benchmarks/reports/v1.1/SUMMARY.json",
]


def main() -> int:
    problems: list[str] = []
    for name in REQUIRED:
        if not (ROOT / name).is_file():
            problems.append(f"missing required artifact: {name}")
    try:
        json.loads((ROOT / "config/opencode/opencode.sanitized.json").read_text(encoding="utf-8"))
        json.loads((ROOT / "manifests/source-inventory.json").read_text(encoding="utf-8"))
    except Exception as exc:
        problems.append(f"invalid JSON: {exc}")
    for item in ROOT.rglob("*"):
        if not item.is_file() or ".git" in item.parts:
            continue
        rel = item.relative_to(ROOT)
        # Python caches created by the validation itself are gitignored and
        # deliberately skipped; all other forbidden paths remain failures.
        if "__pycache__" in rel.parts:
            continue
        if item.suffix.lower() in FORBIDDEN_SUFFIXES or set(rel.parts) & FORBIDDEN_PARTS:
            problems.append(f"forbidden artifact: {rel}")
            continue
        if item.stat().st_size > 2_000_000:
            problems.append(f"unexpectedly large artifact: {rel}")
        try:
            text = item.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            problems.append(f"non-text artifact: {rel}")
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                problems.append(f"possible secret: {rel}")
                break
    if problems:
        print("FAILED")
        print("\n".join(problems))
        return 1
    print("OK: structural and secret-pattern checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
