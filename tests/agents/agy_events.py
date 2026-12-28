"""The answer, or the tools used, of an `agy -p --output-format stream-json` run."""

import json
import sys


def events(path: str) -> list[dict]:
    found = []
    with open(path, encoding="utf-8", errors="replace") as lines:
        for line in lines:
            try:
                found.append(json.loads(line))
            except ValueError:
                continue
    return found


def answer(path: str) -> str:
    for event in events(path):
        if event.get("event") == "result":
            return str(event["result"].get("response", ""))
    return ""


def tools(path: str) -> str:
    """How many tool calls, which of them asked pkgpls (its MCP tools, or its CLI), and tokens."""
    calls = pkgpls = 0
    spent = "no result"
    for event in events(path):
        if event.get("event") == "result":
            usage = event["result"].get("usage", {})
            spent = f"{usage.get('input_tokens')}+{usage.get('cache_read_tokens')} in"
            spent += f", {usage.get('output_tokens')} out"
        step = event.get("step_update") or {}
        if step.get("step_type") != "tool" or step.get("state") != "DONE":
            continue
        calls += 1
        text = json.dumps(step.get("tool_info", {}).get("parameters", {}))
        name = step.get("tool_name", "")
        if "pkgpls" in name or "find_package" in name or "pkgpls" in text:
            pkgpls += 1
    return f"{calls} tools, {pkgpls} pkgpls calls, {spent}"


if __name__ == "__main__":
    if sys.argv[1] == "--tools":
        print(tools(sys.argv[2]))
    else:
        print(answer(sys.argv[1]))
