#!/bin/sh
# The agent battery on Claude Code, each task with and without the pkgpls plugin of this repository.
#   tests/agents/run-claude.sh OUT claude-haiku-5-5 [task...]
# Writes OUT/<model>/<mode>/<task>/ with the task's files, events.jsonl and answer.txt, then grades.
# The user's own settings and plugins are not read. SRC is a folder with the pkgpls to test, for the
# installed one by default. JOBS sessions run at a time, 3 by default: each takes about 400 MB.
set -u
out=$1 model=$2
shift 2
here=$(cd "$(dirname "$0")" && pwd)
tasks=${*:-"a_audio b_kafka c_aio d_ssl e_qt f_docker"}
mkdir -p "$out" && out=$(cd "$out" && pwd)
path=$PATH
[ -n "${SRC:-}" ] && sh "$here/shim.sh" "$out/bin" "$SRC" && path=$out/bin:$PATH
one() {
    mode=$1 task=$2 dir=$out/$model/$1/$2 with=$PATH
    rm -rf "${dir:?}" && mkdir -p "$dir/work"
    python3 -I "$here/cases.py" write "$task" "$dir/work"
    cd "$dir/work" || exit
    set -- --model "$model" --setting-sources project --permission-mode auto
    # The session is kept, as a person's is: the hook reads the request in it
    # Without the connectors of the account, in both modes. It leaves out the plugin's server too
    set -- "$@" --strict-mcp-config
    if [ "$mode" = with ]; then
        with=$path
        set -- "$@" --plugin-dir "$here/../.." --allowedTools "mcp__pkgpls" \
            --mcp-config '{"mcpServers":{"pkgpls":{"command":"pkgpls","args":["mcp"]}}}'
    fi
    start=$(date +%s)
    # Nothing of a session of Claude Code that may be running this
    env -i HOME="$HOME" USER="${USER:-}" LANG="${LANG:-C.UTF-8}" TERM=dumb PATH="$with" \
        timeout 300 claude -p "$(python3 -I "$here/cases.py" prompt "$task")" \
        --output-format stream-json --verbose "$@" >"$dir/events.jsonl" 2>"$dir/err" </dev/null
    echo "$(($(date +%s) - start))" >"$dir/seconds"
    python3 -I "$here/claude_events.py" --answer "$dir/events.jsonl" >"$dir/answer.txt"
}
for mode in without with; do
    running=0
    for task in $tasks; do
        one "$mode" "$task" &
        running=$((running + 1))
        [ $((running % ${JOBS:-3})) = 0 ] && wait
    done
    wait
done
for mode in without with; do
    for task in $tasks; do
        dir=$out/$model/$mode/$task
        echo "$model $mode $task $(cat "$dir/seconds")s $(python3 -I "$here/claude_events.py" \
            "$dir/events.jsonl") | $(python3 -I "$here/grade.py" "$task" "$dir/answer.txt" | head -1)"
    done
done
