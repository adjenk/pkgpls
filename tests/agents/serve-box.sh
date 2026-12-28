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
while [ ! -e "$desk/$id.status" ]; do sleep 0.1; done
cat "$desk/$id.out"
exit "$(cat "$desk/$id.status")"
END
chmod 755 "$2/box"
while [ ! -e "$desk/stop" ]; do
    for ask in "$desk"/*.ask; do
        [ -e "$ask" ] || continue
        id=${ask%.ask}
        mv "$ask" "$id.run"
        # Several at once, as in any terminal: agents read the log of a build while it runs
        {
            bash "$here/box.sh" run "$box" "$(cat "$id.run")" >"$id.out" 2>&1
            echo $? >"$id.part" && mv "$id.part" "$id.status"
        } &
    done
    sleep 0.1
done
