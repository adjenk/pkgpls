import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from pkgpls import turns

PROGRAM = """
import sys, time
from pathlib import Path
from pkgpls.turns import in_turn
def work():
    with open(sys.argv[2], "a") as f: f.write("x")
    print("begun", flush=True)
    while not Path(sys.argv[3]).exists(): time.sleep(.02)
    print("built", file=sys.stderr, flush=True)
    print("the report")
    return 7
sys.exit(in_turn([sys.argv[1]], work))
"""


@pytest.fixture
def start(tmp_path):
    env = os.environ | {"TMPDIR": str(tmp_path), "PYTHONPATH": str(Path("src").resolve())}
    env.pop(turns.INSIDE, None)
    running = []

    def begin(name):
        argv = [sys.executable, "-c", PROGRAM, name, tmp_path / "count", tmp_path / "go"]
        one = subprocess.Popen(
            argv, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
        )
        running.append(one)
        return one

    yield begin
    for one in running:
        one.kill()
        one.wait()


def _until(ready):
    for _ in range(500):
        if ready():
            return
        time.sleep(0.02)
    raise AssertionError("it did not happen")


def _count(folder):
    return (folder / "count").read_text() if (folder / "count").exists() else ""


def test_the_same_command_again_follows_the_first(start, tmp_path):
    first = start("one")
    _until(lambda: _count(tmp_path) == "x")
    second = start("one")
    assert "is at work on the same command" in second.stdout.readline()
    assert second.stdout.readline() == "begun\n"  # while the first is still at it
    (tmp_path / "go").touch()
    assert first.wait(10) == second.wait(10) == 7
    assert second.stdout.read() == "built\nthe report\n"
    assert _count(tmp_path) == "x"  # it was done once


def test_another_command_waits_and_then_has_its_turn(start, tmp_path):
    start("one")
    _until(lambda: _count(tmp_path) == "x")
    second = start("two")
    assert "waiting for it to end" in second.stdout.readline()
    assert _count(tmp_path) == "x"
    (tmp_path / "go").touch()
    assert second.wait(10) == 7 and _count(tmp_path) == "xx"


def test_when_the_first_is_stopped_the_second_does_it(start, tmp_path):
    first = start("one")
    _until(lambda: _count(tmp_path) == "x")
    second = start("one")
    second.stdout.readline()
    first.kill()
    _until(lambda: _count(tmp_path) == "xx")
    (tmp_path / "go").touch()
    assert second.wait(10) == 7


def test_a_run_inside_a_run_does_not_wait_for_itself(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv(turns.INSIDE, raising=False)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    assert turns.in_turn(["a"], lambda: turns.in_turn(["b"], lambda: 5)) == 5
    assert turns.INSIDE not in os.environ
    state = json.loads((tmp_path / f"pkgpls-{os.getuid()}" / "state").read_text())
    assert state["code"] == 5 and state["command"][1:] == ["a"]


def test_a_folder_that_others_can_write_to_is_not_used(monkeypatch, tmp_path):
    monkeypatch.delenv(turns.INSIDE, raising=False)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    folder = tmp_path / f"pkgpls-{os.getuid()}"
    folder.mkdir()
    folder.chmod(0o777)
    assert turns.in_turn(["a"], lambda: 3) == 3 and not list(folder.iterdir())
    folder.rmdir()
    folder.symlink_to(tmp_path)
    assert turns.in_turn(["a"], lambda: 3) == 3 and list(tmp_path.iterdir()) == [folder]
