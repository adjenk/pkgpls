#!/bin/sh
# Real builds by an agent in a bare Linux, with and without the pkgpls command in it, see box.sh.
#   BOXES=DIR IMAGES=DIR TASK=three tests/agents/run-builds.sh OUT debian-13 MODEL...
# A model is claude-*, gpt-* or gemini-*. One at a time: a build takes the machine's memory. Every run has a
# fresh copy of the same box, and the agent reaches it only by ./box, from its own sandbox.
set -u
out=$1 distro=$2
shift 2
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$out" && out=$(cd "$out" && pwd)
for mode in without with; do
    [ -e "$BOXES/base-$mode" ] && continue
    if [ "$mode" = with ]; then export PKGPLS=1; else unset PKGPLS; fi
    bash "$here/box.sh" new "base-$mode" "$distro" || exit 1
done
unset PKGPLS
one() {
    model=$1 mode=$2 dir=$out/$1/$2 box=run-$1-$2
    [ -e "$dir/grade" ] && return
    rm -rf "${dir:?}" "${BOXES:?}/$box" && mkdir -p "$dir/work"
    cp -a "$BOXES/base-$mode" "$BOXES/$box"
    prompt=$(RUN=./box bash "$here/box.sh" prompt "$box")
    sh "$here/serve-box.sh" "$box" "$dir/work" 2>"$dir/serve.err" &
    cd "$dir/work" || exit
    while [ ! -x box ]; do sleep 0.1; done
    start=$(date +%s)
    case $model in
    claude-*)
        env -i HOME="$HOME" USER="${USER:-}" LANG=C.UTF-8 TERM=dumb PATH="$PATH" BASH_MAX_TIMEOUT_MS=1200000 \
            timeout "${LIMIT:-1500}" claude -p "$prompt" --model "$model" --setting-sources project \
            --permission-mode auto --strict-mcp-config --allowedTools "Bash(./box:*)" \
            --output-format stream-json --verbose >"$dir/events.jsonl" 2>"$dir/err" </dev/null
        events=claude_events.py
        ;;
    gpt-*)
        timeout "${LIMIT:-1500}" codex exec --ignore-user-config --ephemeral --skip-git-repo-check \
            --json -s workspace-write -m "$model" -C "$dir/work" -o "$dir/answer.txt" "$prompt" \
            >"$dir/events.jsonl" 2>"$dir/err" </dev/null
        events=codex_events.py
        ;;
    gemini-*)
        # Off in both modes: the only difference is the command in the box
        agy plugin disable pkgpls >/dev/null
        timeout "${LIMIT:-1500}" agy -p "$prompt" --model "$model" --no-server --mode auto \
            --print-timeout "${LIMIT:-1500}s" --output-format stream-json \
            >"$dir/events.jsonl" 2>"$dir/err" </dev/null
        agy plugin enable pkgpls >/dev/null
        events="agy_events.py --tools"
        ;;
    esac
    seconds=$(($(date +%s) - start))
    touch "$dir/work/.box/stop" && wait
    # shellcheck disable=SC2086 # the script and its option
    (cd "$here" && python3 -I $events "$dir/events.jsonl") >"$dir/use"
    bash "$here/box.sh" grade "$box" >"$dir/grade"
    cp "$BOXES/$box/calls.tsv" "$dir/" && rm -rf "${BOXES:?}/$box"
    echo "$model $mode ${seconds}s $(cat "$dir/use") | $(tr '\n' ' ' <"$dir/grade")"
}
for model; do
    for mode in without with; do one "$model" "$mode"; done
done
