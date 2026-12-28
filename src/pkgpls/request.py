"""Which releases the person asked about, when the agent only reads a log of another system.

"This build.log is from our debian:13 image" is in the request, not in the log. Without it the
hook would answer for this machine, and the agent would have to ask again. The agent's own record of
the session is read here, on this machine, for the names of releases and nothing else.
"""

from __future__ import annotations

import contextlib
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .distro import UnknownDistro, find_distro

MAX_TRANSCRIPT = 4 << 20
MAX_RELEASES = 4
_FAMILY = (
    r"debian|ubuntu|fedora|alpine|rhel|red ?hat(?: enterprise linux)?|rocky(?:linux)?|almalinux"
    r"|centos|amazon ?linux|opensuse(?:[/ -]leap)?|leap"
)
# With its version, as "debian" alone can be any. These few have none, and arch and void are words
_RELEASE = re.compile(
    rf"\b(?:({_FAMILY})(?: linux)?[:\s_-]{{0,2}}v?(\d{{1,4}}(?:\.\d{{1,2}})?)(?![\d.]*\d)"
    r"|(tumbleweed|arch ?linux|void ?linux|wolfi|bullseye|bookworm|trixie|focal|jammy|noble))\b",
    re.IGNORECASE,
)
_NAMES = {
    **dict.fromkeys(("leap", "opensuse leap", "opensuse/leap", "opensuse-leap"), "opensuse"),
    **dict.fromkeys(("red hat", "redhat", "red hat enterprise linux"), "rhel"),
    **{"amazon linux": "amazonlinux", "arch linux": "arch", "archlinux": "arch"},
    **{"void linux": "void", "voidlinux": "void"},
}


def releases_asked(payload: Mapping[str, Any]) -> list[str]:
    """The releases that the last request names, in its order."""
    return releases_in(_request(payload))


def releases_in(text: str) -> list[str]:
    found: list[str] = []
    for family, version, alone in _RELEASE.findall(text):
        name = " ".join((family or alone).lower().split())
        wanted = _NAMES.get(name, name) + (f":{version}" if version else "")
        with contextlib.suppress(UnknownDistro):
            found.append(find_distro(wanted).id)
    return list(dict.fromkeys(found))[:MAX_RELEASES]


def _request(payload: Mapping[str, Any]) -> str:
    if isinstance(said := payload.get("lastUserInput"), str):  # Antigravity
        return said
    path = Path(str(payload.get("transcript_path") or ""))
    with contextlib.suppress(OSError, ValueError):
        if path.is_file():
            with path.open("rb") as file:
                file.seek(max(0, path.stat().st_size - MAX_TRANSCRIPT))
                lines = file.read(MAX_TRANSCRIPT).splitlines()
            for line in reversed(lines):
                if b'"user"' in line and (text := _said_by_the_user(line)):
                    return text
    return ""


def _said_by_the_user(line: bytes) -> str:
    """The text of a message that a person wrote: not a tool's result, which is a user's too."""
    try:
        entry = json.loads(line)
    except ValueError:  # the first line, cut
        return ""
    if not isinstance(entry, dict) or entry.get("isMeta"):
        return ""
    message = entry.get("message") or entry.get("payload")  # Claude Code, Codex
    if not isinstance(message, dict) or message.get("role") != "user":
        return ""
    content = message.get("content")
    if isinstance(content, str):
        return content
    parts = [part for part in content or [] if isinstance(part, dict)]
    if any(part.get("type") == "tool_result" for part in parts):
        return ""
    return "\n".join(str(part.get("text") or "") for part in parts)
