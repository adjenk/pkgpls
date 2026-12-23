"""`pkgpls run --install -- sh -c "python3 -m venv v && v/bin/pip install ..."`, step by step.

Agents write several commands in one script, and `run` knows what pip builds only from pip's own
command. A plain script is run here one command at a time, as the shell would, so that each has all
that `run` does. One with anything else in it (loops, other pipes, files written) is left whole to
the shell: to guess what it means would be worse than to know less.
"""

from __future__ import annotations

import os
import re
import shutil
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .runner import Report

SHELLS = {"sh", "bash", "dash", "ash", "zsh"}
UNREAD = (
    "pkgpls knows what a `pip install` needs before it fails only if that is the command itself or"
    " part of a plain script (a && b). This one was run whole: give it the pip command alone."
)
_NAME = r"[A-Za-z_]\w*"
_VARIABLE = re.compile(rf"\$(?:({_NAME})|\{{({_NAME})\}})")
_ASSIGNED = re.compile(rf"({_NAME})=(.*)", re.S)
# What only shortens or joins the output, which is short here anyway
_QUIET = re.compile(r"2>&1|(?:[12&]?>>?)[ \t]*/dev/null(?![\w./-])")
_SHORTENS = {"tail", "head", "cat"}
# Words of the shell itself, that no program can do in its place
_OF_THE_SHELL = {"if", "then", "else", "elif", "fi", "for", "while", "until", "do", "done"}
_OF_THE_SHELL |= {"case", "esac", "function", "select", "eval", "exec", "exit", "return", "trap"}
_OF_THE_SHELL |= {"read", "shift", "unset", "alias", "pushd", "popd", "wait", "umask", "ulimit"}
_OF_THE_SHELL |= {"local", "declare", "readonly", "time", "[[", "{", "}", "!"}


@dataclass
class _Word:
    parts: list[tuple[str, bool, bool]] = field(default_factory=list)  # text, variable, quoted

    def add(self, text: str, variable: bool = False, quoted: bool = False) -> None:
        self.parts.append((text, variable, quoted))

    @property
    def plain(self) -> str:
        return "".join(f"${text}" if variable else text for text, variable, _ in self.parts)

    def words(self, values: dict[str, str]) -> list[str]:
        """What the shell makes of it: a variable without quotes can be several words, or none."""
        text = "".join(values.get(t, "") if variable else t for t, variable, _ in self.parts)
        if any(variable and not quoted for _, variable, quoted in self.parts):
            return text.split()
        first, _, quoted = self.parts[0] if self.parts else ("", False, True)
        return [text if quoted or not first.startswith("~") else os.path.expanduser(text)]


@dataclass
class Step:
    words: list[_Word]
    after: str  # "&&", or ";" for one that runs whatever came of the one before


def _split(script: str) -> list[Step] | None:
    """The commands of a plain script, or nothing if there is more in it than that."""
    steps: list[Step] = []
    words: list[_Word] = []
    word: _Word | None = None
    after, piped, at = ";", False, 0

    def end(operator: str) -> bool:
        nonlocal words, word, after, piped
        if word:
            words.append(word)
        word = None
        if piped:  # into this command
            if not words or words[0].plain not in _SHORTENS or len(words) > 3:
                return False
        elif words:
            steps.append(Step(words, after))
        elif operator not in ("\n", ""):
            return False
        if words or not steps:
            after = "&&" if operator == "&&" else ";"
        words, piped = [], operator == "|"
        return True

    while at < len(script):
        char = script[at]
        if not word and (quiet := _QUIET.match(script, at)):
            at = quiet.end()
            continue
        if script.startswith("&&", at):
            if not end("&&"):
                return None
            at += 2
            continue
        if char in "\n;" or (char == "|" and not script.startswith("||", at)):
            if not end(char):
                return None
        elif char in " \t\r":
            words, word = [*words, word] if word else words, None
        elif char == "\\" and at + 1 < len(script):
            at += 1
            if script[at] != "\n":
                word = word or _Word()
                word.add(script[at], quoted=True)
        elif char == "'":
            close = script.find("'", at + 1)
            if close < 0:
                return None
            word = word or _Word()
            word.add(script[at + 1 : close], quoted=True)
            at = close
        elif char == '"':
            found = re.compile(r'"((?:[^"\\`]|\\.)*)"', re.S).match(script, at)
            word = word or _Word()
            if not found or not _inside(found[1], word):
                return None
            at = found.end() - 1
        elif char == "$":
            variable = _VARIABLE.match(script, at)
            if not variable:
                return None  # $(...), $?, ${a:-b}
            word = word or _Word()
            word.add(variable[1] or variable[2], variable=True)
            at = variable.end() - 1
        elif char in "|&<>()`*?" or (char == "#" and not word):
            return None
        else:
            word = word or _Word()
            word.add(char)
        at += 1
    return steps if end("") and not piped else None


def _inside(text: str, word: _Word) -> bool:
    """Read what is between double quotes. False if it is more than text and variables."""
    word.add("", quoted=True)
    at = 0
    while at < len(text):
        if text[at] == "\\" and at + 1 < len(text) and text[at + 1] in '"\\$`\n':
            word.add("" if text[at + 1] == "\n" else text[at + 1], quoted=True)
            at += 2
        elif text[at] == "$":
            variable = _VARIABLE.match(text, at)
            if not variable:
                return False
            word.add(variable[1] or variable[2], variable=True, quoted=True)
            at = variable.end()
        else:
            word.add(text[at], quoted=True)
            at += 1
    return True


def script_of(command: Sequence[str]) -> str:
    """The script that this command gives to a shell, or that it is: one word with spaces."""
    if len(command) == 1 and re.search(r"\s", command[0]) and not Path(command[0]).exists():
        return command[0]
    # -c, -lc, -ec: not -x, which is to see the commands, nor what comes after the script
    shell = len(command) == 3 and Path(command[0]).name in SHELLS
    if shell and re.fullmatch(r"-[el]*c", command[1]):
        return ("set -e\n" if "e" in command[1] else "") + command[2]
    return ""


def steps_of(script: str) -> list[Step]:
    """Its commands, if they are plain and pip builds something in one of them."""
    if "install" not in script or "--no-binary" not in script:
        return []
    steps = _split(script) or []
    for step in steps:
        first, last = step.words[0].plain, step.words[-1].plain
        # Of what a script can source, only the activation of an environment is known here
        if first in _OF_THE_SHELL or (first in ("source", ".") and Path(last).name != "activate"):
            return []
    return steps


def run_steps(steps: Sequence[Step], run: Callable[[list[str]], Report]) -> Report | None:
    """Each command in its turn. The folder and the variables are as before when it ends."""
    folder, before = Path.cwd(), dict(os.environ)
    values, reports, code, strict = dict(os.environ), [], 0, False
    try:
        for step in steps:
            if code and (step.after == "&&" or strict):
                continue
            words = [word for one in step.words for word in one.words(values)]
            given = {}
            while words and (assigned := _ASSIGNED.fullmatch(words[0])):
                given[assigned[1]] = assigned[2]
                words = words[1:]
            if not words:
                values |= given
                os.environ.update({k: v for k, v in given.items() if k in os.environ})
                continue
            if words[0] == "set":
                strict = strict or any(re.fullmatch(r"-\w*e\w*", word) for word in words[1:])
            elif words[0] in ("cd", "export", "source", "."):
                code = _of_the_shell(words, values)
            elif words[0] not in ("true", ":"):
                kept = {name: os.environ.get(name) for name in given}
                os.environ.update(given)
                program = shutil.which(words[0]) if re.match(r"(?:pip|python)", words[0]) else None
                report = run([program or words[0], *words[1:]])
                for name, value in kept.items():
                    os.environ.pop(name) if value is None else os.environ.update({name: value})
                reports.append(report)
                code = report.code
    finally:
        os.chdir(folder)
        os.environ.clear()
        os.environ.update(before)
    return _together(reports, code) if reports else None


def _of_the_shell(words: Sequence[str], values: dict[str, str]) -> int:
    changed: dict[str, str] = {}
    if words[0] == "cd":
        try:
            os.chdir(words[1] if len(words) > 1 else Path.home())
        except OSError:
            return 1
        changed["PWD"] = str(Path.cwd())
    elif words[0] == "export":
        for word in words[1:]:
            name, equals, value = word.partition("=")
            changed[name] = value if equals else values.get(name, "")
    else:  # an environment of Python, and nothing else is read
        file = Path(words[1] if len(words) > 1 else "")
        if not file.is_file():
            return 1
        place = file.resolve().parent
        changed = {"VIRTUAL_ENV": str(place.parent), "PATH": f"{place}:{values.get('PATH', '')}"}
    values |= changed
    os.environ.update(changed)
    return 0


def _together(reports: Sequence[Report], code: int) -> Report:
    """One report of them all, with the log of the one that failed or that did the most."""
    main = reports[-1] if code else max(reports, key=lambda one: one.seconds)
    main.code = code
    main.rounds = sum(one.rounds for one in reports)
    main.seconds = sum(one.seconds for one in reports)
    for one in reports:
        if one is not main:
            for name in ("installed", "refused", "conflicts", "wanted", "advice", "worked"):
                kept = getattr(main, name)
                kept[:0] = [item for item in getattr(one, name) if item not in kept]
            for name in ("failed", "not_loading", "partial", "not_packaged"):
                getattr(main, name).update(getattr(one, name))
    return main
