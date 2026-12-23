import os
from pathlib import Path

import pytest

from pkgpls import script
from pkgpls.runner import Report

BUILD = "pip install --no-binary one one"


def ran(text, monkeypatch, fails=()):
    """The commands that this script runs, each with where it ran and a variable that it saw."""
    seen = []

    def run(words):
        seen.append((words, Path.cwd().name, os.environ.get("SHOWN", "")))
        report = Report(int(words[0] in fails), Path("/log"), rounds=1)
        report.installed = [f"{words[0]}-dev"]
        return report

    monkeypatch.setattr(script.shutil, "which", lambda name: None)
    report = script.run_steps(script.steps_of(text), run)
    return report, seen


def commands(text, monkeypatch, fails=()):
    return [words for words, _, _ in ran(text, monkeypatch, fails)[1]]


def test_the_script_of_an_agent_is_run_one_command_at_a_time(monkeypatch):
    # As it was written in the sixth test, where nothing of it was read
    text = "python3 -m venv /w && /w/bin/pip install -U pip && /w/bin/pip install --no-binary a a"
    assert script.script_of(["sh", "-c", text]) == text
    assert script.script_of([text]) == text
    report, seen = ran(text, monkeypatch)
    assert [words[0] for words, _, _ in seen] == ["python3", "/w/bin/pip", "/w/bin/pip"]
    assert (report.code, report.rounds) == (0, 3)
    assert sorted(report.installed) == ["/w/bin/pip-dev", "python3-dev"]


@pytest.mark.parametrize(
    "text, expected",
    [
        (f"a; {BUILD}", [["a"], BUILD.split()]),  # a fails, and this does not mind
        (f"a && {BUILD}", [["a"]]),
        (f"a && b; {BUILD}", [["a"], BUILD.split()]),
        (f"set -e\na\n{BUILD}", [["a"]]),
        (f"a\n\n{BUILD}\n", [["a"], BUILD.split()]),
    ],
)
def test_what_comes_after_a_failure_is_as_in_the_shell(monkeypatch, text, expected):
    assert commands(text, monkeypatch, fails=("a",)) == expected


@pytest.mark.parametrize(
    "tail", [" 2>&1 | tail -20", " 2>&1 | tail -n 5", " >/dev/null 2>&1", " 2>/dev/null", " | cat"]
)
def test_what_only_shortens_the_output_is_left_out(monkeypatch, tail):
    assert commands(BUILD + tail, monkeypatch) == [BUILD.split()]


def test_quotes_and_variables_are_as_in_the_shell(monkeypatch):
    text = f"""P="two three"; {BUILD} 'numpy<2' "a $P" $P x\\ y ${{NONE}} a[b]"""
    last = commands(text, monkeypatch)[-1]
    assert last[-6:] == ["numpy<2", "a two three", "two", "three", "x y", "a[b]"]


def test_the_folder_and_the_environment_are_of_the_script_only(monkeypatch, tmp_path):
    (tmp_path / "in").mkdir()
    monkeypatch.chdir(tmp_path)
    before = dict(os.environ)
    text = f"cd in && export SHOWN=1 && {BUILD} && cd .. && SHOWN=2 b && c"
    seen = ran(text, monkeypatch)[1]
    assert [(where, shown) for _, where, shown in seen] == [
        ("in", "1"),
        (tmp_path.name, "2"),
        (tmp_path.name, "1"),
    ]
    assert Path.cwd() == tmp_path and dict(os.environ) == before


def test_an_activated_environment_is_the_one_whose_pip_runs(monkeypatch, tmp_path):
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "activate").write_text("")
    pip = tmp_path / "bin" / "pip"
    pip.write_text("#!/bin/sh\n")
    pip.chmod(0o755)
    seen = []
    steps = script.steps_of(f". {tmp_path}/bin/activate && {BUILD}")
    script.run_steps(steps, lambda words: seen.append(words) or Report(0, Path("/log")))
    assert seen[0][0] == str(pip)


@pytest.mark.parametrize(
    "text",
    [
        f"for p in a b; do {BUILD}; done",
        f"{BUILD} || true",
        f"{BUILD} > /tmp/log",
        f"{BUILD} | grep x",
        f"{BUILD} $(cat list)",
        f"{BUILD} &",
        f"({BUILD})",
        f"{BUILD} 'open",
        f"{BUILD} *.whl",
        f"source ./settings && {BUILD}",
        "make && make install",  # nothing that pip builds: there is no more to know
    ],
)
def test_a_script_that_is_not_plain_is_left_to_the_shell(text):
    assert script.steps_of(text) == []


@pytest.mark.parametrize(
    "command", [["sh", "-xc", BUILD], ["sh", "-c", BUILD, "name"], ["pip", "install", "a"]]
)
def test_other_commands_are_no_script(command):
    assert script.script_of(command) == ""
