#!/usr/bin/env python3
"""PostToolUse hook: after an Edit/Write to a Python file under apps/api, run ruff on that one file.
Silent when clean; on findings, exit 2 so the problems are fed back to Claude immediately (cheap, ~50 ms)."""
import json
import subprocess
import sys
from pathlib import Path

data = json.load(sys.stdin)
path = Path((data.get("tool_input") or {}).get("file_path", ""))
api = Path(__file__).resolve().parents[2] / "apps" / "api"
ruff = api / ".venv" / "bin" / "ruff"
if path.suffix != ".py" or api not in path.resolve().parents or not ruff.exists() or not path.exists():
    sys.exit(0)
r = subprocess.run([str(ruff), "check", "-q", "--output-format=concise", str(path)], cwd=api,
                   capture_output=True, text=True)
if r.returncode:
    print(f"ruff found issues in {path.name}:\n{r.stdout.strip()[:1500]}", file=sys.stderr)
    sys.exit(2)
