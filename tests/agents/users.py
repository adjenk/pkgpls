"""Runs a bwrap command in a system with 65,536 real users, where newuidmap can give them, and that
does not wait for the disk.

python3 -I users.py bwrap ARGUMENTS. Some tests of projects become `nobody` and look in /proc that
they did. In a box of one user they fail, and who runs them loses time that a real system does not
take. dpkg waits for the disk at each file, which would be most of what is measured on a slow one:
the kernel answers those calls at once, so that the box needs no library of its own, which a careful
model finds and studies.
"""

import os
import platform
import pwd
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

# Of each processor its number for the kernel, and those of fsync, fdatasync, sync, syncfs and
# sync_file_range
_WAIT_FOR_THE_DISK = {
    "x86_64": (0xC000003E, (74, 75, 162, 306, 277)),
    "aarch64": (0xC00000B7, (82, 83, 81, 267, 84)),
}


def no_waiting(machine: str) -> bytes:
    """A filter of seccomp: these calls end at once and well, and every other goes on."""
    if machine not in _WAIT_FOR_THE_DISK:
        return b""
    kernel, calls = _WAIT_FOR_THE_DISK[machine]
    load, same, end = 0x20, 0x15, 0x06
    lines = [(load, 0, 0, 4), (same, 0, len(calls) + 1, kernel), (load, 0, 0, 0)]
    lines += [(same, len(calls) - i, 0, call) for i, call in enumerate(calls)]
    lines += [(end, 0, 0, 0x7FFF0000), (end, 0, 0, 0x00050000)]
    return b"".join(struct.pack("HBBI", *line) for line in lines)


def first(file: str) -> str:
    """Where the range of this user begins in /etc/subuid or /etc/subgid."""
    names = (pwd.getpwuid(os.getuid()).pw_name, str(os.getuid()))
    lines = [line.split(":") for line in Path(file).read_text().splitlines()]
    return next(line[1] for line in lines if line[0] in names)


def main(command: list[str]) -> int:
    given, more = [], []
    if calls := no_waiting(platform.machine()):
        rules, written = os.pipe()
        os.write(written, calls)
        os.close(written)
        given, more = [rules], ["--seccomp", str(rules)]
    if not (shutil.which("newuidmap") and shutil.which("newgidmap")):
        return subprocess.run([command[0], *more, *command[1:]], pass_fds=given).returncode
    (says, said), (go, goes) = os.pipe(), os.pipe()
    more += ["--unshare-user", "--info-fd", str(said), "--userns-block-fd", str(go)]
    box = subprocess.Popen([command[0], *more, *command[1:]], pass_fds=(*given, said, go))
    for one in (*given, said, go):
        os.close(one)
    if of_child := re.search(rb'"child-pid": *(\d+)', os.read(says, 4096)):
        pid = of_child[1].decode()
        for tool, own, file in (
            ("newuidmap", os.getuid(), "/etc/subuid"),
            ("newgidmap", os.getgid(), "/etc/subgid"),
        ):
            subprocess.run([tool, pid, "0", str(own), "1", "1", first(file), "65535"], check=True)
        os.write(goes, b"\n")
    return box.wait()


if __name__ == "__main__":
    status = main(sys.argv[1:])
    sys.exit(status if status >= 0 else 128 - status)
