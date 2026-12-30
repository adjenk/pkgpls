"""Runs a bwrap command in a system with 65,536 real users, where newuidmap can give them.

python3 -I users.py bwrap ARGUMENTS. Some tests of projects become `nobody` and look in /proc that
they did. In a box of one user they fail, and who runs them loses time that a real system does not
take.
"""

import os
import pwd
import re
import shutil
import subprocess
import sys
from pathlib import Path


def first(file: str) -> str:
    """Where the range of this user begins in /etc/subuid or /etc/subgid."""
    names = (pwd.getpwuid(os.getuid()).pw_name, str(os.getuid()))
    lines = [line.split(":") for line in Path(file).read_text().splitlines()]
    return next(line[1] for line in lines if line[0] in names)


def main(command: list[str]) -> int:
    if not (shutil.which("newuidmap") and shutil.which("newgidmap")):
        return subprocess.run(command).returncode
    (says, said), (go, goes) = os.pipe(), os.pipe()
    more = ["--unshare-user", "--info-fd", str(said), "--userns-block-fd", str(go)]
    box = subprocess.Popen([command[0], *more, *command[1:]], pass_fds=(said, go))
    os.close(said)
    os.close(go)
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
