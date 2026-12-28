#!/bin/sh
# The agent battery on OpenAI's Codex CLI, each task with and without pkgpls (MCP server and hook).
#   tests/agents/run-codex.sh OUT gpt-6-luna [task...]
# Writes OUT/<model>/<mode>/<task>/ with the task's files, events.jsonl and answer.txt, then grades.
# The user's own configuration is not read or changed. SRC is a folder with the pkgpls to test, for
# the installed one by default. The hook is ours, so --dangerously-bypass-hook-trust stands for the
# review that Codex asks a person for.
set -u
out=$1 model=$2
shift 2
here=$(cd "$(dirname "$0")" && pwd)
tasks=${*:-"a_audio b_kafka c_aio d_ssl e_qt f_docker"}
run="pkgpls"
[ -n "${SRC:-}" ] && run="env PYTHONPATH=$SRC python3 -m pkgpls"
one() {
    mode=$1 task=$2 dir=$out/$model/$1/$2
    rm -rf "${dir:?}" && mkdir -p "$dir/work"
    python3 -I "$here/cases.py" write "$task" "$dir/work"
    set -- --ignore-user-config --ephemeral --skip-git-repo-check --json -s workspace-write
    if [ "$mode" = with ]; then
        set -- "$@" -c 'mcp_servers.pkgpls.command="sh"' \
            -c "mcp_servers.pkgpls.args=[\"-c\",\"exec $run mcp\"]" --dangerously-bypass-hook-trust \
            -c "hooks.PostToolUse=[{matcher=\"^Bash\$\",hooks=[{type=\"command\",command=\"$run hook\",timeout=60}]}]"
    fi
    start=$(date +%s)
    timeout 300 codex exec "$@" -m "$model" -C "$dir/work" -o "$dir/answer.txt" \
        "$(python3 -I "$here/cases.py" prompt "$task")" >"$dir/events.jsonl" 2>"$dir/err" </dev/null
    echo "$(($(date +%s) - start))" >"$dir/seconds"
    [ -e "$dir/answer.txt" ] || : >"$dir/answer.txt"
}
for mode in without with; do
    for task in $tasks; do one "$mode" "$task" & done
    wait
done
for mode in without with; do
    for task in $tasks; do
        dir=$out/$model/$mode/$task
        echo "$model $mode $task $(cat "$dir/seconds")s $(python3 -I "$here/codex_events.py" \
            "$dir/events.jsonl") | $(python3 -I "$here/grade.py" "$task" "$dir/answer.txt" | head -1)"
    done
done
