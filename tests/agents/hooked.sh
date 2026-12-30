#!/bin/sh
# hooked.sh FILE.run, in a box served with the hook alone (see box.sh serve): what Claude Code does around
# a command that has pkgpls as its hook. The agent is told nothing before, and has no pkgpls command: it
# only reads what the hook says. What the command says goes to FILE.out, as without the hook.
ask=$(cat "$1") said=${1%.run}.out
event() { python3 -I -c '
import json, sys
name, command, *out = sys.argv[1:]
event = {"session_id": "box", "cwd": "/", "hook_event_name": name, "tool_name": "Bash",
         "tool_input": {"command": command}}
if out:
    event["tool_response"] = {"stdout": open(out[0], errors="replace").read()[-900000:], "stderr": ""}
json.dump(event, sys.stdout)' "$@" | PYTHONPATH=/opt/hook python3 -c '
import sys
from pkgpls.hook import main
sys.exit(main())' | python3 -I -c '
import json, sys
said = sys.stdin.read()
if said:
    said = json.loads(said)["hookSpecificOutput"]
    print(said.get("permissionDecisionReason") or said.get("additionalContext") or "")'; }
stop=$(event PreToolUse "$ask")
if [ -n "$stop" ]; then
    echo "$stop" && echo "stopped	$ask" | head -n 1 >>/run/desk/hook.log
    exit 2
fi
sh -c "$ask"
status=$?
name=PostToolUse && [ $status = 0 ] || name=PostToolUseFailure
more=$(event $name "$ask" "$said")
[ -z "$more" ] || { printf '\n%s\n' "$more" && echo "told	$ask" | head -n 1 >>/run/desk/hook.log; }
exit $status
