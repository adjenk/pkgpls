#!/bin/sh
# The agent battery on Antigravity's CLI (agy), each task with and without the pkgpls plugin.
#   agy plugin install .          # once, from this repository
#   tests/agents/run-agy.sh OUT gemini-helium-high [task...]
# Writes OUT/<model>/<mode>/<task>/ with the task's files, events.jsonl and answer.txt, then grades.
# The plugin is enabled or disabled for all of agy, so the two modes run one after the other, and it
# is left enabled. SRC is a folder with the pkgpls to test, for the installed one by default.
set -u
out=$1 model=$2
shift 2
here=$(cd "$(dirname "$0")" && pwd)
tasks=${*:-"a_audio b_kafka c_aio d_ssl e_qt f_docker"}
mkdir -p "$out" && out=$(cd "$out" && pwd)
path=$PATH
[ -n "${SRC:-}" ] && sh "$here/shim.sh" "$out/bin" "$SRC" && path=$out/bin:$PATH
one() {
    mode=$1 task=$2 dir=$out/$model/$1/$2
    rm -rf "${dir:?}" && mkdir -p "$dir/work"
    python3 -I "$here/cases.py" write "$task" "$dir/work"
    cd "$dir/work" || exit
    [ "$mode" = with ] && PATH=$path
    start=$(date +%s)
    # --no-server: a shared one would have the PATH of whoever started it
    timeout 300 agy -p "$(python3 -I "$here/cases.py" prompt "$task")" --model "$model" --no-server \
        --mode auto --print-timeout 290s --output-format stream-json \
        >"$dir/events.jsonl" 2>"$dir/err" </dev/null
    echo "$(($(date +%s) - start))" >"$dir/seconds"
    python3 -I "$here/agy_events.py" "$dir/events.jsonl" >"$dir/answer.txt"
}
for mode in without with; do
    if [ "$mode" = with ]; then agy plugin enable pkgpls; else agy plugin disable pkgpls; fi >/dev/null
    for task in $tasks; do one "$mode" "$task" & done
    wait
done
for mode in without with; do
    for task in $tasks; do
        dir=$out/$model/$mode/$task
        echo "$model $mode $task $(cat "$dir/seconds")s $(python3 -I "$here/agy_events.py" --tools \
            "$dir/events.jsonl") | $(python3 -I "$here/grade.py" "$task" "$dir/answer.txt" | head -1)"
    done
done
