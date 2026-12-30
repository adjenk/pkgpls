"""Before an install runs: is every name in it a package here? If not, what is it called?

A package manager refuses the whole command for one name it does not have, and an agent finds out
after waiting. The proof that a name does not exist is the package manager's own index on this
machine, never pkgpls's maps, which do not list every package. The maps give the right name.
The same command sent again goes through, so a mistake here cannot stand in anyone's way.
"""

from __future__ import annotations

import difflib
import hashlib
import os
import re
import shlex
import shutil
import tempfile
import time
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from . import processor
from .distro import Distro, find_distro, supported
from .offer import for_projects, instead
from .survey import provider
from .turns import at_work
from .verify import Run, _apt_candidates, _run, package_manager

# What each package manager's install looks like after its name, and the options that take a word
_INSTALLS = {
    "apt": ("apt", {"install"}),
    "apt-get": ("apt", {"install"}),
    "dnf": ("dnf", {"install", "in"}),
    "yum": ("dnf", {"install"}),
    "zypper": ("zypper", {"install", "in"}),
    "pacman": ("pacman", {"-S", "-Sy", "-Syu"}),
}
# A package that every index has. Without it there is no index yet, and nothing is known.
_CONTROL = "bash"
# The names an index has, asked without refreshing it and without root
_QUERIES = {
    "apt": ["apt-cache", "policy"],
    "dnf": ["dnf", "-q", "-C", "repoquery", "--qf", "%{name}\n"],
    "zypper": ["zypper", "-q", "--no-refresh", "-n", "search", "--match-exact", "-t", "package"],
    "pacman": ["pacman", "-Ssq"],
}
# Another name for what a package provides, or a group: the package manager takes these too
_PROVIDES = {
    "apt": ["apt-cache", "showpkg"],
    "dnf": ["dnf", "-q", "-C", "repoquery", "--whatprovides"],
    "zypper": ["zypper", "-q", "--no-refresh", "-n", "search", "--provides", "--match-exact"],
    "pacman": ["pacman", "-Sp", "--print-format", "%n"],
}
# These change which packages exist, in this command or from another place
_OTHER_SOURCES = re.compile(
    r"add-apt-repository|sources\.list|\.repo\b|addrepo|zypper\s.*\bar\b|copr|epel|rpmfusion"
    r"|config-manager|pacman\.conf|--add-architecture|\brpm\s+-[iU]|\bdpkg\s+-i"
)
_REPOSITORY_OPTIONS = re.compile(
    r"-t|-o|-c|-r|--(?:repo|repoid|enablerepo|from|root|installroot|releasever|config|dbpath"
    r"|target-release|option|setopt=reposdir).*"
)
_REDIRECTION = re.compile(r"\d*(?:>>?|<)(?:&\d|&?\s*[^\s;|&]+)")
_PLAIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+_-]*[A-Za-z0-9+]")
_WRAPPERS = {"sudo", "env", "nice", "time", "command", "exec", "doas"}
MAX_NAMES, MAX_COMMAND = 60, 20_000
MAX_ASKED = 8  # zypper takes seconds for each
# Packages that are only recommended, from which on an install is stopped once to say so. In set
# 5 of our benchmark three models waited 11 minutes for them, one of them for 1,536 packages, where
# the three that left the recommended ones out waited one minute, one of them for 180.
# An install of R with 133 of them, 85 MB, took 109 s, by our estimate a third of it for them
MANY_RECOMMENDED = 100
# Or fewer that are large
MUCH_RECOMMENDED = 75_000_000  # bytes to download


def to_install(command: str) -> tuple[str, list[str]]:
    """The package manager and the plain package names, or nothing when unsure of any of it."""
    if len(command) > MAX_COMMAND or _OTHER_SOURCES.search(command):
        return "", []
    found, names = "", []
    for part in re.split(r"[;|&\n]+", _REDIRECTION.sub(" ", command)):
        try:
            words = shlex.split(part, comments=True)
        except ValueError:  # a quote that ends in another part
            continue
        while words and (words[0] in _WRAPPERS or re.match(r"\w+=|-", words[0])):
            words.pop(0)
        manager, verbs = _INSTALLS.get(words[0].rpartition("/")[2] if words else "", ("", set()))
        verb = next((i for i, word in enumerate(words) if word in verbs), 0)
        if not manager or not verb:
            continue
        options = [word for word in words[1:] if word.startswith("-") and word not in verbs]
        if any(_REPOSITORY_OPTIONS.fullmatch(option) for option in options):
            continue
        found = manager
        # A variable, a file, a version, a group or a pattern is not ours to judge
        names += [word for word in words[verb + 1 :] if _PLAIN.fullmatch(word)]
    return found, list(dict.fromkeys(names))[:MAX_NAMES]


def in_index(names: Sequence[str], manager: str, run: Run = _run) -> set[str]:
    """Those that are packages in the index, in one question to the package manager."""
    if manager == "pacman":
        output = run([*_QUERIES[manager], f"^({'|'.join(map(re.escape, names))})$"])
        return set(output.split()) & set(names)
    output = run([*_QUERIES[manager], *names])
    if manager == "apt":
        return {name for name, (_, sources) in _apt_candidates(output).items() if sources}
    if manager == "zypper":
        rows = (line.split("|") for line in output.splitlines())
        return {row[1].strip() for row in rows if len(row) > 2} & set(names)
    return set(output.split()) & set(names)


def missing(names: Sequence[str], manager: str, run: Run = _run) -> list[str]:
    """Those that the package manager's own index does not have, under any name."""
    there = in_index([_CONTROL, *names], manager, run)
    if _CONTROL not in there:
        return []
    absent = [name for name in names if name not in there]
    # One question for all of them, and one for each only if something came back
    if len(absent) > 1 and not _provided(absent, manager, run):
        return absent
    return [name for name in absent[:MAX_ASKED] if not _provided([name], manager, run)]


def _provided(names: Sequence[str], manager: str, run: Run) -> bool:
    """Whether some package provides any of them."""
    if manager == "pacman" and len(names) > 1:  # it stops at the first that it does not have
        return True
    # To dnf, words apart are "provides this and is called that"
    output = run([*_PROVIDES[manager], *([",".join(names)] if manager == "dnf" else names)])
    if manager == "apt":
        return re.search(r"^Reverse Provides: *\n(?!Package: )\S", output, re.MULTILINE) is not None
    if manager == "zypper":
        return " | " in output
    return bool(output.strip())


def right_names(names: Sequence[str], distro: Distro, manager: str, run: Run = _run) -> list[str]:
    """One line for each: its name here, or where it exists, or names that look like it."""
    here = {name: provider(f"package:{name}", distro) for name in names}
    alike = {name: _alike(name, distro) for name in names if not here[name]}
    offered = {package.partition("@")[0] for package in here.values() if package}
    offered |= {package for packages in alike.values() for package in packages}
    real = in_index(sorted(offered), manager, run) if offered else set()
    lines = []
    for name in names:
        package = (here[name] or "").partition("@")[0]
        close = [other for other in alike.get(name, []) if other in real]
        if package in real and package != name:
            lines.append(f"- {name}: here it is {package}")
        elif others := elsewhere(name, distro):
            lines.append(
                f"- {name}: no package known in {distro.id} with what it has. Packaged in"
                f" {', '.join(others)}"
            )
        elif close:
            lines.append(f"- {name}: unknown. Names that look like it: {', '.join(close)}")
        else:
            lines.append(f"- {name}: unknown here")
    return lines


def _alike(name: str, distro: Distro) -> list[str]:
    """libsystemd-devel, systemd-devel. Not hdf5-devel for hdf4-devel, which is another library."""
    stem, numbers = _stem(name), re.findall(r"\d+", name)
    packages: dict[str, list[str]] = {}
    for package in sorted({value.partition("@")[0] for value in distro.packages.values()}):
        # The cheap questions first: there are tens of thousands
        if _for_builds(package) != _for_builds(name) or abs(len(package) - len(name)) > 6:
            continue
        if re.findall(r"\d+", package) == numbers:
            packages.setdefault(_stem(package), []).append(package)
    close = difflib.get_close_matches(stem, packages, n=3, cutoff=0.88)
    return [package for one in close for package in packages[one]][:3]


def _stem(package: str) -> str:
    return re.sub(r"-(?:dev|devel)$", "", package.lower().removeprefix("lib"))


def _for_builds(package: str) -> bool:
    return package.endswith(("-dev", "-devel"))


def elsewhere(name: str, distro: Distro) -> list[str]:
    """Up to three other distributions, each with its newest release that has these files."""
    found: dict[str, str] = {}
    for release in supported():
        other = find_distro(release)
        if other.name != distro.name and provider(f"package:{name}", other):
            found[other.name] = release
    return list(found.values())[:3]


def answer(
    payload: Mapping[str, Any],
    release: str | None,
    *,
    run: Run = _run,
    folder: Path | None = None,
) -> dict[str, Any] | None:
    command = str((payload.get("tool_input") or {}).get("command", ""))
    session = str(payload.get("session_id"))
    if waits := _peeks(command, session, folder):
        return _stop(waits)
    if waits := _looks_at_manager(command, session, folder):
        return _stop(waits)
    if large := processor.reason(command, str(payload.get("cwd") or "")):
        return _stop(large) if _first_time(session, command, folder) else None
    # Once in a session, whatever the command: who read it and goes on by hand has a reason
    if release and (better := instead(command, find_distro(release))):
        return _stop(better) if _first_time(session, "the offer of get", folder) else None
    manager, names = to_install(command)
    if not names or not release or manager != package_manager():
        return None
    absent = missing(names, manager, run)
    if not absent:
        heavy = recommended(command, names, manager, run) or blind(command, manager, run)
        if not heavy or not _first_time(session, command, folder):
            return None
        return _stop(f"{more}\n{heavy}" if (more := for_projects(names)) else heavy)
    if not _first_time(session, command, folder):
        return None
    distro = find_distro(release)
    reason = "\n".join(
        [
            f"pkgpls stopped this install before it ran: {manager} has no such package on"
            f" {distro.id}, and would install none of the others either.",
            *right_names(absent, distro, manager, run),
            "Run it with the names corrected, or without them. The same command sent again is"
            " not stopped.",
        ]
    )
    return _stop(reason)


_PEEKS = re.compile(
    r"/pkgpls-\S*|pkgpls/(?:get|runner|turns)\.py|\.cpanm/\S*build\.log|gem_make\.out|\bmkmf\.log"
    r"|\bpgrep\b|\bps -|^\s*sleep \d+\s*$"
)


_LOOKS = re.compile(
    r"\b(?:pgrep|pidof|ps)\b.*\b(?:apt|apt-get|dpkg|dnf5?|yum|zypper|pacman|apk)\b"
    r"|^\s*sleep \d+\s*$",
    re.DOTALL,
)


def _looks_at_manager(command: str, session: str, folder: Path | None) -> str:
    """To one that looks whether its own apt-get has ended: Haiku did it five times in one."""
    if not _LOOKS.search(command) or not shutil.which("pkgpls"):
        return ""
    from .hook import installing

    manager = installing()
    if not manager or not _first_time(session, "a package manager at work", folder):
        return ""
    return (
        f"pkgpls stopped this command before it ran, to say this once: {manager} is still at work."
        " Run `pkgpls wait` in the place of looking again: it ends when the installation does."
        " The same command sent again is not stopped."
    )


_SLEEPS_FIRST = re.compile(
    r"\bsleep \d{2,}\b.*\bpkgpls wait\b|^\s*sleep \d{2,}\s*(?:;|&&|\n)\s*(?:cat|tail|head|ls)\b",
    re.DOTALL,
)


def _peeks(command: str, session: str, folder: Path | None) -> str:
    """What to say to one that looks at how a `pkgpls get` goes, once for each `get`. An agent
    did it 23 times in one, and its whole conversation is read again with each."""
    running = at_work()
    # Haiku 5.5 slept for 240 s before `pkgpls wait`, and `get` had ended after 31 of them. And
    # in another run before it read what `get` had printed, for 112 s too long
    if running and _SLEEPS_FIRST.search(command):
        if not _first_time(session, f"a sleep before pkgpls wait {running}", folder):
            return ""
        return (
            "pkgpls stopped this command before it ran, to say this once: `pkgpls get` is at work,"
            " and `pkgpls wait` ends as soon as it does, with its report. Run that, without a sleep"
            " before it. The same command sent again is not stopped."
        )
    if not _PEEKS.search(command) or re.search(r"\bpkgpls (?:get|run|wait)\b", command):
        return ""
    if not running or not _first_time(session, f"pkgpls at work {running}", folder):
        return ""
    minutes = (time.time() - running[1]) / 60
    return (
        f"pkgpls is at work for {minutes:.0f} min, and its log says nothing that its report does"
        " not. Run `pkgpls wait` with the longest time limit that your tool has: it ends when the"
        " work ends, with the report. The same command sent again is not stopped."
    )


def recommended(command: str, names: Sequence[str], manager: str, run: Run = _run) -> str:
    """What to say of an install by apt that brings many packages that nothing needs, or nothing.
    apt itself counts them, and installs nothing for it: with --print-uris it only says what it
    would download, in half the time that -s takes."""
    if manager != "apt" or "recommends" in command.lower():
        return ""
    count = ["apt-get", "install", "-y", "-qq", "--print-uris"]
    asks = ([*count, *names], [*count, "--no-install-recommends", *names])
    with ThreadPoolExecutor(len(asks)) as pool:
        whole, lean = map(_brought_by, pool.map(run, asks))
    more, size = whole[0] - lean[0], whole[1] - lean[1]
    if not lean[0] or (more < MANY_RECOMMENDED and size < MUCH_RECOMMENDED):
        return ""
    return (
        f"pkgpls stopped this install before it ran: it brings {whole[0]} packages, and {more} of"
        f" them, {size / 1e6:.0f} MB, are only recommended, not needed. With"
        f" --no-install-recommends it brings {lean[0]} and takes much less time. Add that, with"
        " ca-certificates if something is downloaded later. If the recommended ones are wanted, the"
        " same command sent again is not stopped."
    )


def blind(command: str, manager: str, run: Run = _run) -> str:
    """What to say of `apt-get update && apt-get install` where there is no index yet: neither the
    names nor what they bring can be seen before it runs. One run in five of agents began so, and
    they waited up to 11 minutes for packages that were only recommended."""
    if manager != "apt" or "recommends" in command.lower() or not _UPDATES.search(command):
        return ""
    if in_index([_CONTROL], manager, run):
        return ""
    return (
        "pkgpls stopped this command before it ran: apt has no index here yet, so nothing could be"
        " checked of what it installs. Run `apt-get update` alone, and then the install with"
        " --no-install-recommends: without that, apt also brings what is only recommended, at times"
        " more than a thousand packages. The same command sent again is not stopped."
    )


_UPDATES = re.compile(r"\bapt(?:-get)?\s[^;&|]*\bupdate\b")


def _brought_by(uris: str) -> tuple[int, int]:
    """The packages, and the bytes of all of them. Each line is 'address' file size sum."""
    sizes = re.findall(r"^'\S+\.deb' \S+ (\d+)", uris, re.MULTILINE)
    return len(sizes), sum(map(int, sizes))


def _stop(reason: str) -> dict[str, Any]:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


def _first_time(session: str, command: str, folder: Path | None) -> bool:
    """False when it was stopped before, or when that could not be remembered."""
    folder = folder or Path(tempfile.gettempdir()) / f"pkgpls-{os.getuid()}"
    key = hashlib.sha256(f"{session}\n{command}".encode()).hexdigest()[:32]
    try:
        folder.mkdir(mode=0o700, exist_ok=True)
        if folder.is_symlink() or folder.stat().st_uid != os.getuid():
            return False
        (folder / key).touch(exist_ok=False)
    except OSError:
        return False
    return True
