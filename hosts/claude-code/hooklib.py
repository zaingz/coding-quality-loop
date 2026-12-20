"""Shared stdlib helpers for Quality Loop host hook shims."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def json_input() -> dict:
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def project_root(data: dict) -> Path:
    cwd = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd())
    # A hook must never crash: if git itself is unavailable, fall back to cwd.
    try:
        proc = subprocess.run(
            ["git", "-C", str(cwd), "rev-parse", "--show-toplevel"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=False,
        )
    except OSError:
        return cwd
    return Path(proc.stdout.strip()) if proc.returncode == 0 and proc.stdout.strip() else cwd


def record_path(root: Path) -> Path:
    name = os.environ.get("QUALITY_LOOP_RECORD")
    path = root / (name or ".quality-loop/agent-record.json")
    if not path.is_file():
        if name or path.exists():
            raise ValueError(f"Missing Quality Loop record at {path}")
        if (root / "agent-record.json").is_file():
            raise ValueError("Move agent-record.json to .quality-loop/agent-record.json before continuing.")
    return path


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        raise ValueError(f"Cannot read {path}. Repair the JSON before editing.") from None
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {path}.")
    return data


def deny_pretool(reason: str) -> int:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))
    return 0
