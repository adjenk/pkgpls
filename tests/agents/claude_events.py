"""Commands, calls to pkgpls, tokens and cost of a `claude -p --output-format stream-json` run."""

from __future__ import annotations

import json
import sys
from pathlib import Path

commands = calls = fresh = cached = written = 0
answer, spent = "", "no result: it ran out of time"
for line in Path(sys.argv[-1]).read_text(encoding="utf-8").splitlines():
    try:
        event = json.loads(line)
    except ValueError:
        continue
    if event.get("type") == "assistant":
        for part in event["message"].get("content") or []:
            if part.get("type") == "tool_use":
                commands += part["name"] == "Bash"
                calls += "pkgpls" in part["name"]
    if event.get("type") == "result":
        usage = event.get("usage") or {}
        # A command left behind that ends begins another turn, with a result of its own. The cost is
        # already of the whole session
        fresh += usage.get("input_tokens", 0) + usage.get("cache_creation_input_tokens", 0)
        cached += usage.get("cache_read_input_tokens", 0)
        written += usage.get("output_tokens", 0)
        spent = f"{fresh}+{cached} in, {written} out"
        spent += f", ${event.get('total_cost_usd', 0):.4f}"
        answer = str(event.get("result") or "")
print(answer if "--answer" in sys.argv else f"{commands} commands, {calls} pkgpls calls, {spent}")
