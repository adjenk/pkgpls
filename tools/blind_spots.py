"""Find what pkgpls cannot read yet.

    PYTHONPATH=src python3 tools/blind_spots.py             the messages in tests/blind_spots.json
    PYTHONPATH=src python3 tools/blind_spots.py --mine DIR  logs that pkgpls reads nothing in

The first is a list of one typical failure for each language, build system, runtime and
virtualisation tool, with the package that Debian 13 needs. It says where to work next, not how
often users meet each message.

The second needs a System One model (TypeSafe's Jev with a key, see triage.py, or --url for a
server on this machine). The words of a log that exist in the maps are the options, and the model
chooses the one that is missing, so it cannot make a package up. It is right often enough to show a
person where a rule is missing, and not often enough to answer an agent: see docs/frontier.md.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from pkgpls.distro import Distro, find_distro
from pkgpls.modules import is_module
from pkgpls.survey import names_in, one_of_each, provider, wrong_versions
from triage import MODEL, URL, api_key, question, tail

MESSAGES = Path(__file__).resolve().parents[1] / "tests" / "blind_spots.json"
MAX_OPTIONS = 24  # Jev and Tev1 take 26
_WORD = re.compile(r"[A-Za-z0-9_][\w.+/:-]*[\w+]")
ASK = (
    "A command failed on Linux with this output. Which of these does the machine lack? Words that"
    " only appear in the message, such as the program that failed, are not missing."
)


def verdict(message: dict[str, str], distro: Distro) -> str:
    """right, blind (no answer) or wrong. `needs` has the packages that would do, or nothing."""
    text = message["text"]
    names = one_of_each(names_in(text), distro)
    found = {package.partition("@")[0] for name in names if (package := provider(name, distro))}
    wanted = set(message["needs"].split())
    if message.get("not_a_package"):
        return "wrong" if found else "right"
    if found & wanted:
        return "right"
    return "wrong" if found else "blind"


def show(distro: Distro) -> int:
    areas: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    messages = json.loads(MESSAGES.read_text())
    for message in messages:
        areas[message["area"]][verdict(message, distro)].append(message["tool"])
    right = 0
    for area, found in areas.items():
        right += len(found["right"])
        total = sum(map(len, found.values()))
        print(f"{area}: {len(found['right'])} of {total}")
        for kind in ("wrong", "blind"):
            if found[kind]:
                print(f"  {kind}: {', '.join(found[kind])}")
    print(f"all: {right} of {len(messages)}")
    return 0


def _forms(word: str) -> Iterator[str]:
    """The names a word can stand for, the likeliest first."""
    base = word.rpartition("/")[2]
    if ".so" in base:
        yield base if ".so." in base else f"-l{base.partition('.so')[0].removeprefix('lib')}"
    elif word.endswith((".h", ".hpp")):
        yield word
    elif word.endswith(".pm") or "::" in word:
        yield "perl:" + word.removesuffix(".pm").replace("/", "::")
    elif word.endswith((".sty", ".cls")):
        yield f"tex:{base}"
    else:
        yield from (f"bin:{base}", f"{base}.pc", f"-l{base.removeprefix('lib')}")
        yield from (f"{kind}:{base}" for kind in ("python", "php", "gst", "erlang"))


def options(text: str, distro: Distro) -> dict[str, tuple[str, str]]:
    """word -> (name, package), for the last words of the text that the maps have."""
    found: dict[str, tuple[str, str]] = {}
    for word in reversed(list(dict.fromkeys(_WORD.findall(text)))):
        known = ((name, provider(name, distro)) for name in _forms(word))
        if match := next(((name, package) for name, package in known if package), None):
            shown = match[0] if is_module(match[0]) else word.rpartition("/")[2]
            found.setdefault(shown, match)
        if len(found) == MAX_OPTIONS:
            break
    return found


def request_body(text: str, words: list[str], model: str) -> dict[str, Any]:
    criteria = {f"option_{place}": f"{word} is missing." for place, word in enumerate(words)}
    criteria["none"] = "None of these is what is missing."
    ask = {"type": "choice", "instructions": ASK, "criteria": criteria}
    return {"model": model, "state": text, "questions": {"cause": ask}}


def mine(folder: Path, distro: Distro, key: str, model: str, url: str) -> int:
    logs = [path for path in sorted(folder.rglob("*.log")) if path.is_file()]
    unread = 0
    for path in logs:
        text = tail(path)
        if names_in(text) or wrong_versions(text):
            continue
        unread += 1
        found = options(text, distro)
        if not found:
            print(f"{path.name}: no word of it is in the maps")
            continue
        answer = question(request_body(text, list(found), model), key, url)
        if answer["choice"] == "none":
            print(f"{path.name}: nothing missing ({answer['confidence']:.2f})")
            continue
        word, (name, package) = list(found.items())[int(answer["choice"].removeprefix("option_"))]
        print(f"{path.name}: {word} -> {name}, {package} ({answer['confidence']:.2f}); check it")
    print(f"{unread} of {len(logs)} logs have nothing pkgpls reads")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--distro", default="debian:13")
    parser.add_argument("--mine", type=Path, metavar="DIR", help="a folder with *.log files")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--url", default=URL, help="another server of the same API")
    arguments = parser.parse_args(argv)
    distro = find_distro(arguments.distro)
    if not arguments.mine:
        return show(distro)
    key = api_key() if arguments.url == URL else ""
    if key is None:
        parser.error("no TypeSafe API key, and no --url of another server")
    return mine(arguments.mine, distro, key, arguments.model, arguments.url)


if __name__ == "__main__":
    raise SystemExit(main())
