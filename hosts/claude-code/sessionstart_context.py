#!/usr/bin/env python3
"""SessionStart hook: inject compact Quality Loop memory and record status."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from hooklib import json_input, project_root


def _brief_output(root: Path) -> str:
    proc = subprocess.run(
        [sys.executable, str(root / "scripts" / "quality_loop.py"), "brief", "--cwd", str(root)],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        cwd=str(root),
        check=False,
    )
    return proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else ""


def main() -> int:
    root = project_root(json_input())
    brief = _brief_output(root)
    parts: list[str] = []
    if brief:
        parts.append("Quality Loop briefing:\n" + brief[:6000])
    else:
        parts.append("Quality Loop briefing unavailable. Run python3 scripts/quality_loop.py brief for details.")
    memory = root / ".quality-loop" / "memory" / "MEMORY.md"
    if memory.is_file():
        parts.append("Project memory index:\n" + memory.read_text(encoding="utf-8")[:4000])
    payload = {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": "\n\n".join(parts),
        }
    }
    print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
