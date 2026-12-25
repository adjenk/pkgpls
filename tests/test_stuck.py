"""Builds that took all the memory."""

import os
import shutil
import signal
import subprocess
import sys
import time

import pytest

from pkgpls import stuck
from pkgpls.stuck import Process

MB = 1024 * 1024
BUILD = {
    1: Process("ninja", 0, 1.0, 3 * MB),
    2: Process("cc1plus", 9000, 47.0, 911 * MB),
    3: Process("cc1plus", 9000, 46.0, 850 * MB),
    4: Process("python3", 9000, 5.0, 2000 * MB),
}


def later(reads, work, builds=BUILD):
    return {
        pid: one._replace(reads=one.reads + reads, work=one.work + work)
        for pid, one in builds.items()
    }


def test_the_largest_compiler_is_the_one_to_stop():
    # As measured: 551 reads and 1.2 seconds of work in 20 seconds
    assert stuck.largest_if_stuck(BUILD, later(138, 0.3), 20) == 2


@pytest.mark.parametrize(
    "reads, work",
    [
        (20, 12.6),  # as measured when one of them was gone
        (138, 12.6),  # it reads much, and works
        (0, 0.0),  # it waits for a download, or for a lock
    ],
)
def test_builds_that_work_or_wait_are_left_alone(reads, work):
    assert stuck.largest_if_stuck(BUILD, later(reads, work), 20) is None


def test_only_a_large_compiler_is_stopped():
    others = {1: BUILD[4], 2: BUILD[2]._replace(size=90 * MB), 3: BUILD[1]}
    assert stuck.largest_if_stuck(others, later(500, 0.1, others), 20) is None


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="it reads /proc")
def test_only_what_this_process_started_is_seen(tmp_path):
    before = set(stuck.descendants(os.getpid()))
    with subprocess.Popen(["/bin/sh", "-c", "sleep 30 & echo $!; wait"], stdout=-1) as shell:
        sleep = int(shell.stdout.readline())
        mine = stuck.descendants(os.getpid())
        assert set(mine) - before == {shell.pid, sleep} and mine[sleep].name == "sleep"
        assert os.getpid() not in mine and 1 not in mine
        os.kill(sleep, signal.SIGKILL)


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="it reads /proc")
@pytest.mark.parametrize("name, stopped", [("cc1plus", True), ("pip", False)])
def test_what_is_stuck_twice_in_a_row_is_stopped(monkeypatch, tmp_path, name, stopped):
    program = shutil.copy(shutil.which("sleep"), tmp_path / name)
    monkeypatch.setattr(stuck, "MIN_SIZE", 0)
    monkeypatch.setattr(stuck, "MIN_READS", 0)
    said = []
    with subprocess.Popen([program, "30"]) as one:
        with stuck.watched(said.append, every=0.1):
            until = time.monotonic() + (20 if stopped else 1)
            while one.poll() is None and time.monotonic() < until:
                time.sleep(0.05)
        assert (one.poll() == -signal.SIGKILL) is stopped and len(said) == stopped
        one.kill()


def test_an_error_in_the_build_goes_out_of_the_watch():
    with pytest.raises(ValueError), stuck.watched(print):
        raise ValueError
