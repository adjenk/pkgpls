"""The data that a library is there for, and that nothing installs: Text::Hunspell loads without a
dictionary and does no work without one. Four models of six found that out alone, after `get`."""

from __future__ import annotations

import re
import subprocess
from collections.abc import Callable, Iterable, Sequence

_FIELDS = ("Package", "db:Status-Abbrev", "Section", "Depends", "Recommends", "Provides")
_FORMAT = "\\t".join(f"${{{name}}}" for name in _FIELDS) + "\\n"
_INSTALLED = ["dpkg-query", "-W", f"-f={_FORMAT}"]
_SHOW = ["apt-cache", "show", "--no-all-versions"]
MAX_WAIT = 20  # seconds


def _said(command: Sequence[str]) -> str:
    try:
        done = subprocess.run(  # noqa: S603  # no shell, and names of the package manager
            command, capture_output=True, text=True, errors="replace", timeout=MAX_WAIT
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout


def _names(field: str) -> list[list[str]]:
    """`a (>= 1) | b, c:any` is one of a and b, and c."""
    return [
        [name for one in group.split("|") if (name := re.sub(r"[\s(:].*", "", one.strip()))]
        for group in field.split(",")
        if group.strip()
    ]


def left_out(
    packages: Iterable[str], ask: Callable[[Sequence[str]], str] = _said
) -> dict[str, str]:
    """What the libraries of these recommend, is not here and is the same for every processor, so
    data and no program, with the library that wants it. Only Debian and its like say it so."""
    here: dict[str, list[str]] = {}
    given: set[str] = set()
    for line in ask(_INSTALLED).splitlines():
        package, *fields = line.split("\t")
        if len(fields) == len(_FIELDS) - 1 and fields[0].startswith("ii"):
            here[package] = fields[1:]
            given |= {package, *(name for group in _names(fields[4]) for name in group)}
    wanted: dict[str, str] = {}
    for package in packages:
        if package not in here:
            continue
        for library in (name for group in _names(here[package][1]) for name in group):
            section, _, recommends, _ = here.get(library, ["", "", "", ""])
            if section.rpartition("/")[2] != "libs":
                continue
            for group in _names(recommends):
                if group and not given & set(group):
                    wanted.setdefault(group[0], library)
    if not wanted:
        return {}
    data = set()
    for record in ask([*_SHOW, *wanted]).split("\n\n"):
        name = re.search(r"^Package: (\S+)$", record, re.M)
        if name and re.search(r"^Architecture: all$", record, re.M):
            data.add(name[1])
    return {name: library for name, library in wanted.items() if name in data}
