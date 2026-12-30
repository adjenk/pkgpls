"""Before an agent builds a project of R, Perl or Ruby by hand: `pkgpls get` does it all.

An agent hears of `get` from who asks, or not at all. With the hook alone gpt-6-luna built modules
of CPAN one after another for 331 s, where `get` takes them from the distribution or builds them
side by side. This says so once, with the names that the command has.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
from collections.abc import Sequence

from .distro import Distro
from .needs import named, needs_of
from .turns import at_work

MAX_NAMES = 20
MAX_COMMAND = 20_000
_NAMES = {
    "cran": re.compile(r"[A-Za-z][A-Za-z0-9.]*[A-Za-z0-9]"),
    "cpan": re.compile(r"[A-Za-z_]\w*(?:::\w+)*"),
    "gem": re.compile(r"[A-Za-z0-9][\w.-]*"),
}
_R = re.compile(r"\binstall\.packages\s*\(\s*(c\s*\([^()]*\)|[\"'][^\"']+[\"'])([^;}\n]*)")
_QUOTED = re.compile(r"[\"']([^\"']+)[\"']")
# Into another place, of another version, or only to look: what `get` does is not what it asks for
_OTHER = {
    "cran": re.compile(r"\blib\s*=|\brepos\s*=\s*NULL|\btype\s*="),
    "cpan": re.compile(
        r"-[lL]|--local-lib.*|--look|--info|--(?:self-)?(?:upgrade|contained)|--uninstall|-U"
        r"|--test-only|--scandeps|--showdeps|--installdeps|--version|-V|--help|-h|--from|-M|--mirror.*"
    ),
    "gem": re.compile(
        r"-v|--version.*|-i|--install-dir.*|--user-install|-l|--local|-P|-g|--file.*"
    ),
}
_WITH_WORD = {"-j", "--configure-args", "--build-args", "--cascade-search"}
_FIRST = {"sudo", "env", "time", "nice", "exec", "nohup", "timeout", "command"}


def _of_r(command: str) -> list[str]:
    if not re.search(r"\bR(?:script)?\s", command):  # a file that is written or searched
        return []
    plain = command.replace("\\", "")
    names = []
    for match in _R.finditer(plain):
        if _OTHER["cran"].search(match[2]):
            return []
        names += _QUOTED.findall(match[1])
    return names


def _of_words(command: str) -> list[tuple[str, str]]:
    found = []
    for part in re.split(r"[;|&\n]+", re.sub(r"\d?>&?\s*\S+", " ", command)):
        try:
            words = shlex.split(part, comments=True)
        except ValueError:  # a quote that ends in another part
            continue
        while words and (words[0] in _FIRST or re.match(r"\w+=|-|\d+$", words[0])):
            words.pop(0)
        program = words[0].rpartition("/")[2] if words else ""
        kind = {"cpanm": "cpan", "cpan": "cpan", "gem": "gem"}.get(program, "")
        if not kind or (kind == "gem" and words[1:2] != ["install"]):
            continue
        rest = words[2:] if kind == "gem" else words[1:]
        if any(_OTHER[kind].fullmatch(word) for word in rest):
            continue
        rest = [w for i, w in enumerate(rest) if not i or rest[i - 1] not in _WITH_WORD]
        found += [(kind, w) for w in rest if not w.startswith("-") and _NAMES[kind].fullmatch(w)]
    return found


def wanted(command: str) -> list[str]:
    """The projects that this command builds, as `pkgpls get` takes them. None when unsure."""
    if len(command) > MAX_COMMAND or re.search(
        r"\bpkgpls\b|\bdocker\b|\bpodman\b|\bssh\b", command
    ):
        return []
    names = [f"cran:{name}" for name in _of_r(command) if _NAMES["cran"].fullmatch(name)]
    names += [f"{kind}:{name}" for kind, name in _of_words(command)]
    return list(dict.fromkeys(names))[:MAX_NAMES]


_LANGUAGES = {"R", "Rscript", "cpanm", "cpan", "ruby", "gem"}


def early(names: Sequence[str]) -> str:
    """What to add when a language is missing. Agents look for it first, and go on as they are told
    there: the offer before the build comes after they have installed half of it by hand."""
    if not _LANGUAGES & {name.removeprefix("bin:") for name in names}:
        return ""
    if at_work() or not _can_run():
        return ""
    return (
        "If it is to install projects of CRAN, CPAN or RubyGems, install nothing before: one"
        f" `pkgpls get{_no_posit(['cran:'])} cran:NAME cpan:NAME gem:NAME`, with all of them, does"
        " it all. It brings the language, installs what they want, builds them side by side, and"
        f" loads and tests each one. {_SOURCES}"
    )


# Sonnet 5.6 looked at the command, saw that it can use Posit, which its user had not named, and
# built all by hand. Who is offered a command that nobody asked for must know where it takes things
_SOURCES = (
    "It takes a project from the distribution's own repositories where they have it, and where they"
    " do not it runs R's install.packages, cpanm or gem itself, from CRAN, CPAN or rubygems.org and"
    " from nowhere else."
)


def _no_posit(names: Sequence[str]) -> str:
    return " --no-posit" if any(name.startswith("cran:") for name in names) else ""


_ASKED_FOR = re.compile(
    r"\b(?:command\s+-v|which|type|hash)\s+((?:-\w+\s+)*\w[\w.+-]*(?:[ \t]+\w[\w.+-]*)*)"
)


def silent(command: str, output: str) -> list[str]:
    """The languages that a command looked for and that are not in what it printed. `command -v
    Rscript` says nothing when it is not there, and gpt-6-luna went on without having heard of
    `get`: it installed R by hand and read 62 thousand characters of apt in each step after it."""
    asked = [word for match in _ASKED_FOR.finditer(command) for word in match[1].split()]
    return [
        f"bin:{name}"
        for name in dict.fromkeys(asked)
        if name in _LANGUAGES and not re.search(rf"\b{name}\b", output)
    ]


def _can_run() -> bool:
    return bool(shutil.which("pkgpls") and (not os.geteuid() or shutil.which("sudo")))


_BUILDER = re.compile(r"cpanminus|ruby-dev|r-base(?:-core|-dev)?")
_HEADERS = re.compile(r"lib\S+-dev")


def by_hand(names: Sequence[str]) -> str:
    """What to say before an install of a language with headers of libraries, that comes before a
    build by hand. Haiku 5.5 had read of `get` twice and spent 80 s so, until its build was
    stopped: then it ran `get`, that does all of it."""
    if not any(map(_BUILDER.fullmatch, names)) or not any(map(_HEADERS.fullmatch, names)):
        return ""
    if at_work() or not _can_run():
        return ""
    return (
        "pkgpls stopped this command before it ran, to say this once. If these are for projects of"
        f" CRAN, CPAN or RubyGems, `pkgpls get{_no_posit(['cran:'])} cran:NAME cpan:NAME gem:NAME`,"
        " with all of them, installs what they want and nothing more, builds them side by side"
        f" while it does, and loads and tests each one. {_SOURCES} If they are not, or you prefer"
        " to go on by hand, the same command sent again is not stopped."
    )


def instead(command: str, distro: Distro) -> str:
    """What to say before such a command, or nothing where `get` would not help or cannot run."""
    names = wanted(command)
    # Most gems are only Ruby, and `gem install` is as good for them
    worth = [n for n in names if not n.startswith("gem:") or needs_of([named(n)], distro)]
    if not worth or at_work() or not _can_run():
        return ""
    return (
        "pkgpls stopped this command before it ran, to say this once: `pkgpls get"
        f"{_no_posit(names)} {' '.join(names)}` does this and what comes before and after it. It"
        " installs the libraries, headers and compilers that they want, builds them side by side,"
        f" and then loads each one and runs its own tests or example. {_SOURCES} Add"
        " to it every other project of R, Perl or Ruby that you still want, as"
        " cran:NAME, cpan:NAME or gem:NAME: together they take little more than the slowest one."
        " The same command sent again is not stopped."
    )
