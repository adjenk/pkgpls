"""PyTorch for a machine without an NVIDIA card.

On Linux, the PyTorch of PyPI brings the libraries of a card that most machines do not have. For
2.16.0 on x86_64 pip took 3135 MB, where PyTorch's own build for processors is of 223. An agent
that installs it without a thought waits for all of that. So the install is stopped once, before it
runs, with the option that makes it small; the same command sent again goes through.
"""

from __future__ import annotations

import os
import platform
import re
import shlex
import subprocess
from collections.abc import Sequence
from pathlib import Path

INDEX = "https://download.pytorch.org/whl/cpu"  # PyTorch's own
OPTION = f"--extra-index-url {INDEX}"
UV_OPTION = "--torch-backend cpu"  # uv takes a project from the first index that has it

_OF_TORCH = re.compile(r"(?:torch|torchvision|torchaudio)(?:\[[\w,.-]*\])?(?:[<>=!~][^+@]*)?")
# Another place to install from, or an install that brings nothing
_OWN_PLACE = re.compile(
    r"(?:-i|-f|-t|--(?:index|default-index|index-url|extra-index-url|find-links|no-index|no-deps"
    r"|dry-run|torch-backend|target|platform|config-settings))(?:=.*)?"
)
_WRAPPERS = {"sudo", "env", "nice", "time", "command", "exec"}
_PIP = re.compile(r"pip(?:3(?:\.\d+)?)?")
_PYTHON = re.compile(r"python(?:3(?:\.\d+)?)?")
_INDEXES: tuple[str, ...] = (
    "PIP_INDEX_URL",
    "PIP_EXTRA_INDEX_URL",
    "PIP_FIND_LINKS",
    "PIP_NO_INDEX",
)
_INDEXES += ("UV_INDEX", "UV_INDEX_URL", "UV_DEFAULT_INDEX", "UV_EXTRA_INDEX_URL")
_INDEXES += ("UV_TORCH_BACKEND", "PIP_CONFIG_FILE")
_CONFIGURED = (
    "/etc/pip.conf",
    "~/.config/pip/pip.conf",
    "~/.pip/pip.conf",
    "/etc/xdg/pip/pip.conf",
)
# The driver of NVIDIA, that of a card seen from Windows, and that of AMD's
_CARDS = ("/proc/driver/nvidia", "/dev/nvidiactl", "/dev/nvidia0", "/dev/dxg", "/dev/kfd")
_NVIDIA = "0x10de"


def has_card(root: Path = Path("/")) -> bool:
    """Whether a card is here, even with no driver yet. Yes if it is not known."""
    if any((root / place[1:]).exists() for place in _CARDS):
        return True
    devices = list((root / "sys/bus/pci/devices").glob("*/vendor"))
    try:
        return any(device.read_text().strip() == _NVIDIA for device in devices)
    except OSError:
        return True


def small_index(command: Sequence[str]) -> str:
    """Where pip finds the PyTorch that is made for this machine, which has no card. Nothing if it
    has one, or if this command or this machine says where to install from."""
    if platform.system() != "Linux" or platform.machine() != "x86_64" or has_card():
        return ""
    if any(name in os.environ for name in _INDEXES) or _configured():
        return ""
    said = (
        _OWN_PLACE.fullmatch(word)
        or word.partition("=")[0] in _INDEXES
        or re.match(r"torch\S*[+@]", word)  # a build of its own: torch==2.16.0+cu130
        for word in command
    )
    return "" if any(said) else INDEX


def installs_torch(command: str) -> tuple[str, str]:
    """The option that makes an install of PyTorch small, and the Python that it installs for.
    Nothing when the command says where to take it from, or is not understood."""
    if any(name in command or name in os.environ for name in _INDEXES):
        return "", ""
    for part in re.split(r"[;|&\n]+", command):
        try:
            words = shlex.split(part, comments=True)
        except ValueError:
            continue
        while words and (words[0] in _WRAPPERS or re.match(r"\w+=", words[0])):
            words.pop(0)
        if "install" not in words:
            continue
        at = words.index("install")
        before, after = words[:at], words[at + 1 :]
        if any(_OWN_PLACE.fullmatch(word) for word in after):
            continue
        if not any(_OF_TORCH.fullmatch(word) for word in after):
            continue
        folder, _, program = before[0].rpartition("/") if before else ("", "", "")
        if program == "uv" and before[1:] == ["pip"]:
            return UV_OPTION, ""
        if _PIP.fullmatch(program) and len(before) == 1:
            return OPTION, f"{folder}/python3" if folder else "python3"
        if _PYTHON.fullmatch(program) and before[1:] == ["-m", "pip"]:
            return OPTION, before[0]
    return "", ""


def _is_there(python: str, cwd: str) -> bool:
    """Whether this Python has a PyTorch already, and the install would bring little."""
    code = "import importlib.util, sys; sys.exit(importlib.util.find_spec('torch') is None)"
    try:
        # The Python that the command itself is about to run
        done = subprocess.run(  # noqa: S603
            [python, "-I", "-c", code],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=10,
            cwd=cwd or None,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


def reason(command: str, cwd: str = "", *, root: Path = Path("/")) -> str:
    """Why this install should run in another way, or nothing."""
    option, python = installs_torch(command)
    if not option or platform.system() != "Linux" or platform.machine() != "x86_64":
        return ""
    if has_card(root) or (python and _is_there(python, cwd)) or _configured():
        return ""
    return (
        "pkgpls stopped this install before it ran: there is no NVIDIA card here, and PyPI's"
        " PyTorch brings the libraries for one, about 3 GB to download. PyTorch's own build for"
        " processors is about 0.2 GB. Add this option to the same command:\n"
        f"{option}\n"
        "If the build for a card is what you want, as for an image that runs elsewhere, send the"
        " same command again: it is not stopped."
    )


def _configured(files: Sequence[str] = _CONFIGURED) -> bool:
    """Whether this machine has its own place to install from."""
    for file in files:
        try:
            if re.search(r"^\s*(?:extra-)?index-url|^\s*find-links", _text(file), re.M):
                return True
        except OSError:
            continue
    return False


def _text(file: str) -> str:
    return Path(file).expanduser().read_text(errors="replace")
