#!/bin/sh
# Runs in BOX (see box.sh) the commands that an agent leaves in WORK/.box, so that the agent keeps its own
# sandbox: it cannot start another one inside it.   serve-box.sh BOX WORK
set -u
here=$(cd "$(dirname "$0")" && pwd)
box=$1 desk=$2/.box
mkdir -p "$desk"
cat >"$2/box" <<'END'
#!/bin/sh
# ./box 'COMMAND': run it as root in the Linux system of this task. Its status and output come back
desk=$(cd "$(dirname "$0")" && pwd)/.box
id=$(date +%s%N)-$$
printf '%s' "$*" >"$desk/$id.new" && mv "$desk/$id.new" "$desk/$id.ask"
# As a terminal does: what the command says is here while it runs, and not only when it ends
seen=0
show() {
    [ -e "$desk/$id.out" ] || return 0
    size=$(wc -c <"$desk/$id.out")
    [ "$size" -gt "$seen" ] || return 0
    tail -c +$((seen + 1)) "$desk/$id.out" | head -c $((size - seen))
    seen=$size
}
while [ ! -e "$desk/$id.status" ]; do
    show
    sleep 0.1
done
show
exit "$(cat "$desk/$id.status")"
END
chmod 755 "$2/box"
exec bash "$here/box.sh" serve "$box" "$desk"
