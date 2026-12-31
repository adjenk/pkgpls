"""The hook of the pkgpls plugin, for an agent whose system is a box (see box.sh).

Claude Code runs it as it does for a user, and it hands the event to the pkgpls in the box, with
the command as the box has it. So its answer reaches the agent as that of a hook, and not as text
that a command printed.
"""

import contextlib
import json
import os
import shlex
import sys
import time
from pathlib import Path

desk = Path(os.environ["PKGPLS_DESK"])
event = json.load(sys.stdin)
command = str((event.get("tool_input") or {}).get("command", ""))
with contextlib.suppress(ValueError):  # quotes that do not close: as it is
    words = shlex.split(command)
    for at, word in enumerate(words[:-1]):
        if word.rpartition("/")[2] == "box":
            command = words[at + 1]
            break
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
