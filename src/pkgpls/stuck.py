"""Builds that took all the memory, and that nothing stops.

Without swap, a machine whose memory is full of what compilers hold drops their own code from it
and reads it from the disk again, all the time. No error comes: two builds once did nothing
for 69 minutes. The kernel only stops one of them when there is nothing left
to drop. So this does what the kernel would do: it stops the largest compiler, whose project is
then built again in a way that takes less, and the others go on.
"""

from __future__ import annotations

import contextlib
import os
import signal
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from threading import Event, Thread
from typing import NamedTuple

EVERY = 30.0  # seconds between two looks
LOOKS = 2  # in a row that say the same
# Measured when four compilers were stuck: 0.06 processors and 27 reads each second. With one of
# them gone: 2.5 and 4
MAX_WORK = 0.2  # processors, of all together
MIN_READS = 10  # of memory that has to come from the disk, each second
MIN_SIZE = 256 * 1024 * 1024  # a smaller one is not what fills a machine

# What can be stopped, for its build says so and is tried again. Never pip, or a program of others
_COMPILERS: tuple[str, ...] = (
    "cc1",
    "cc1plus",
    "f951",
    "lto1",
    "lto1-ltrans",
    "rustc",
    "ld",
    "ld.bfd",
    "ld.gold",
)
_COMPILERS += ("ld.lld", "lld", "mold", "clang", "clang++")


class Process(NamedTuple):
    name: str
    reads: int  # major faults
    work: float  # seconds, with those of what it started and has ended
    size: int


def descendants(root: int, proc: Path = Path("/proc")) -> dict[int, Process]:
    """The processes that this one started, and those that they did."""
    found: dict[int, Process] = {}
    children: dict[int, list[int]] = {}
    tick, page = os.sysconf("SC_CLK_TCK"), os.sysconf("SC_PAGE_SIZE")
    for folder in proc.glob("[0-9]*"):
        try:
            said = (folder / "stat").read_text(errors="replace")
            name = said[said.index("(") + 1 : said.rindex(")")]
            rest = said[said.rindex(")") + 2 :].split()
            work = sum(map(int, rest[11:15])) / tick
            one = Process(name, int(rest[9]), work, int(rest[21]) * page)
            children.setdefault(int(rest[1]), []).append(int(folder.name))
        except (OSError, ValueError, IndexError):
            continue  # it ended
        found[int(folder.name)] = one
    mine, waiting = {}, list(children.get(root, ()))
    while waiting:
        pid = waiting.pop()
        if pid not in mine:
            mine[pid] = found[pid]
            waiting += children.get(pid, ())
    return mine


def largest_if_stuck(
    before: Mapping[int, Process], now: Mapping[int, Process], seconds: float
) -> int | None:
    """The compiler to stop, if these processes only read again what they had in memory."""
    both = [(before[pid], one) for pid, one in now.items() if pid in before]
    work = sum(one.work - old.work for old, one in both)
    reads = sum(one.reads - old.reads for old, one in both)
    if work > MAX_WORK * seconds or reads < MIN_READS * seconds:
        return None
    large = {
        pid: one.size
        for pid, one in now.items()
        if one.size >= MIN_SIZE and one.name.startswith(_COMPILERS)
    }
    return max(large, key=large.__getitem__) if large else None


@contextlib.contextmanager
def watched(say: Callable[[str], None], every: float = EVERY) -> Iterator[None]:
    """Watch what this process starts, for as long as this lasts."""
    end = Event()

    def watch() -> None:
        before, looks = descendants(os.getpid()), 0
        while not end.wait(every):
            now = descendants(os.getpid())
            pid = largest_if_stuck(before, now, every)
            before, looks = now, looks + 1 if pid else 0
            if pid and looks >= LOOKS:
                looks = 0
                # What was a compiler then can have ended, and its number be of another now
                again = descendants(os.getpid()).get(pid)
                if again and again.name == now[pid].name:
                    with contextlib.suppress(OSError):
                        os.kill(pid, signal.SIGKILL)
                        size = now[pid].size // (1024 * 1024)
                        say(
                            "the memory is full and nothing moves: stopped the largest compiler"
                            f" ({now[pid].name}, {size} MB)"
                        )

    if not Path("/proc/self/stat").exists():
        yield
        return
    thread = Thread(target=watch, daemon=True)
    thread.start()
    try:
        yield
    finally:
        end.set()
        thread.join()
