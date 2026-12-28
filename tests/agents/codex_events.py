"""The commands, calls to pkgpls and tokens of a `codex exec --json` session."""

from __future__ import annotations

import json
import sys
from pathlib import Path

commands = calls = fresh = cached = written = 0
for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    try:
        event = json.loads(line)
    except ValueError:
        continue
    item = event.get("item") or {}
    if event.get("type") == "item.completed":
        commands += item.get("type") == "command_execution"
        calls += item.get("type") == "mcp_tool_call" and item.get("server") == "pkgpls"
    if usage := event.get("usage"):
        cached += usage["cached_input_tokens"]
        fresh += usage["input_tokens"] - usage["cached_input_tokens"]
        written += usage["output_tokens"]
print(f"{commands} commands, {calls} pkgpls calls, {fresh}+{cached} in, {written} out")
