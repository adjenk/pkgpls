"""What pkgpls answers to the same error on every release, kept so that no fix changes another one.

    PYTHONPATH=src python3 tools/across.py            what is answered now and was not before
    PYTHONPATH=src python3 tools/across.py --accept   keep the answers of now
    PYTHONPATH=src python3 tools/across.py --stages   ask Jev for the stage of each, to compare

The errors are those of tests/blind_spots.json. tests/across.json has the stage at which each one
fails and the answer of each release. It says what changed, not what is right: read the difference
before you accept it. An empty answer is one too, and a package in its place can be a mistake.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter

from blind_spots import MESSAGES
from pkgpls.distro import find_distro, supported
from pkgpls.survey import names_in, one_of_each, provider
from triage import MODEL, api_key, question

ANSWERS = MESSAGES.with_name("across.json")
STAGES = {
    "header": "The compiler, or a check before it, does not find a header (.h) or a module file.",
    "pkg_config": "pkg-config, or a tool that asks it, does not find a library's .pc file.",
    "linker": "The linker does not find a library while it links a program (cannot find -lfoo).",
    "runtime_library": "A program that is already built does not find a shared library or a plugin"
    " when it runs.",
    "program": "A command, compiler or tool is not found.",
    "module": "A module or extension of a language (Python, Perl, PHP, Tcl...) is not found.",
    "data": "A file that is not code is not found: a font, time zone, locale, firmware, style,"
    " schema or certificate.",
    "none": "No package of the Linux distribution solves it.",
}
Answers = dict[str, dict[str, str]]


def answers() -> Answers:
    """The packages for each error, by release."""
    found: Answers = {}
    messages = json.loads(MESSAGES.read_text())
    for release in supported():
        distro = find_distro(release)
        for message in messages:
            names = one_of_each(names_in(message["text"]), distro)
            packages = dict.fromkeys(filter(None, (provider(name, distro) for name in names)))
            found.setdefault(message["tool"], {})[release] = " ".join(packages)
    return found


def changes(before: Answers, now: Answers) -> list[str]:
    """One line for each answer that is not the one that was kept."""
    return [
        f"{tool} on {release}: {before.get(tool, {}).get(release) or 'nothing'}"
        f" -> {now.get(tool, {}).get(release) or 'nothing'}"
        for tool in dict.fromkeys((*before, *now))
        for release in dict.fromkeys((*before.get(tool, {}), *now.get(tool, {})))
        if before.get(tool, {}).get(release) != now.get(tool, {}).get(release)
    ]


def kept() -> tuple[dict[str, str], Answers]:
    """The stage of each error, and its answers."""
    if not ANSWERS.exists():
        return {}, {}
    all_of_them = json.loads(ANSWERS.read_text())
    return (
        {tool: one["stage"] for tool, one in all_of_them.items()},
        {tool: one["answers"] for tool, one in all_of_them.items()},
    )


def keep(stages: dict[str, str], now: Answers) -> None:
    whole = {tool: {"stage": stages.get(tool, ""), "answers": now[tool]} for tool in now}
    ANSWERS.write_text(json.dumps(whole, indent=1, ensure_ascii=False) + "\n")


def ask_for_stages(stages: dict[str, str], key: str) -> None:
    """A second reader: it changes nothing, and what it says otherwise is for a person to read."""
    right = 0
    messages = json.loads(MESSAGES.read_text())
    for message in messages:
        ask = {
            "type": "choice",
            "instructions": "This is the output of a command that failed on Linux. At which stage"
            " did it fail, by what it could not find?",
            "criteria": STAGES,
        }
        body = {"model": MODEL, "state": message["text"], "questions": {"cause": ask}}
        answer = question(body, key)
        mine = stages.get(message["tool"], "")
        right += answer["choice"] == mine
        if answer["choice"] != mine:
            said = f"{answer['choice']} ({answer['confidence']:.2f})"
            print(f"{message['tool']}: {mine or 'no stage'} here, Jev says {said}")
    print(f"the same for {right} of {len(messages)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--accept", action="store_true", help="keep the answers of now")
    parser.add_argument("--stages", action="store_true", help="compare the stages with Jev's")
    arguments = parser.parse_args(argv)
    stages, before = kept()
    if arguments.stages:
        if not (key := api_key()):
            parser.error("no TypeSafe API key")
        ask_for_stages(stages, key)
        return 0
    now = answers()
    changed = changes(before, now)
    print("\n".join([*changed, f"{len(changed)} answers are not the ones that were kept"]))
    if arguments.accept:
        keep(stages, now)
        print(dict(Counter(stages.get(tool) or "no stage" for tool in now)))
        return 0
    return 1 if changed else 0


if __name__ == "__main__":
    raise SystemExit(main())
