"""The hook of the pkgpls plugin, for an agent whose system is a box (see box.sh).

Claude Code runs it as it does for a user, and it hands the event to the pkgpls in the box, with
the command as the box has it. So its answer reaches the agent as that of a hook, and not as text
that a command printed.
"""

import contextlib
import json
import os
import re
import shlex
import sys
import time
from pathlib import Path

desk = Path(os.environ["PKGPLS_DESK"])
event = json.load(sys.stdin)
command = str((event.get("tool_input") or {}).get("command", ""))
inner = []
# `file ./box; ./box 'COMMAND'` names it before it runs it, and it can be run more than once
for run in re.finditer(r"(?:^|[\s;&|(])[^\s;&|(]*?\bbox\s+(?=[\"'])", command):
    words = shlex.shlex(command[run.end() :], posix=True)
    words.whitespace_split, words.commenters = True, ""
    with contextlib.suppress(ValueError):  # quotes that do not close
        inner.append(words.get_token() or "")
command = "\n".join(inner) or command
event["tool_input"] = {**(event.get("tool_input") or {}), "command": command}
event["cwd"] = "/"
event.pop("transcript_path", None)
name = f"{time.time_ns()}-{os.getpid()}"
(desk / f"{name}.new").write_text(json.dumps(event))
(desk / f"{name}.new").rename(desk / f"{name}.event")
said, end = desk / f"{name}.said", time.monotonic() + 55
while not said.exists() and time.monotonic() < end:
    time.sleep(0.05)
text = said.read_text() if said.exists() else ""
if text:
    kind = "stopped" if "permissionDecision" in text else "told"
    with (desk / "hook.log").open("a") as log:
        log.write(f"{kind}\t{command.splitlines()[0] if command else ''}\n")
    print(text)
