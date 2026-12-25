"""The memory that builds can take, and what is done just before it ends.

Without swap, a machine whose memory is full of what compilers hold drops their own code from it
and reads it from the disk again, all the time. No error comes, and the kernel stops nothing while
there is something left to drop: two builds once did nothing for 69 minutes. Nor can a program that
is there see it and act, for its own code is dropped too: one that was started then took minutes to
begin.

So when little is left only the largest compiler goes on, and the others wait where they are: it is
the nearest to its end, and what it held is then theirs. Nothing of their work is lost. If that is
not enough the largest is stopped, and its project is built again in a way that takes less.
"""

from __future__ import annotations

import contextlib
import os
import re
import signal
import time
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from threading import Event, Thread
from typing import NamedTuple

EVERY = 0.25  # seconds between two looks: four compilers can take 400 MB in one
# In the stall that was measured 62 MB of 3600 were left for the code of all the programs. That of
# rustc alone takes more than 200
SHORT = 300 * 1024 * 1024
SHARE = 0.08  # of all the memory, where that is less
MIN_SIZE = 128 * 1024 * 1024  # a smaller one is not what fills a machine
# What the largest one can still take when the others begin to wait, over what is short
TIGHT = 1100 * 1024 * 1024
TIGHT_SHARE = 0.3
STUCK = 60  # seconds without any work, by the one that the others wait for

# What can be stopped, for its build says so and is tried again. Never pip, or a program of others
_COMPILERS: tuple[str, ...] = ("cc1", "f951", "lto1", "rustc", "ld", "lld", "mold", "clang")

PROC, GROUPS = Path("/proc"), Path("/sys/fs/cgroup")


class Room(NamedTuple):
    left: int  # bytes, with what is only a copy of files
    total: int


class Process(NamedTuple):
    name: str
    size: int
    parent: int = 0
    work: int = 0  # the time that it took of the processors


def _number(file: Path, name: str = "") -> int | None:
    """The number in this file, or beside this name in it."""
    try:
        found = re.search(rf"^{name}:?\s*(\d+)", file.read_text(), re.M)
    except OSError:
        return None
    return int(found[1]) if found else None


def rooms(swap: bool = False) -> list[Room]:
    """The memory left: of the machine, and of each group that holds this program. A container, or
    a service, can have less than its machine."""
    found = []
    info = PROC / "meminfo"
    spare = (_number(info, "SwapFree") or 0) * 1024 if swap else 0
    available, total = _number(info, "MemAvailable"), _number(info, "MemTotal")
    if available is not None and total:
        found.append(Room(available * 1024 + spare, total * 1024))
    try:
        mine = re.search(r"^0::/(.*)$", (PROC / "self/cgroup").read_text(), re.M)
    except OSError:
        mine = None
    group = GROUPS / (mine[1] if mine else "")
    for folder in (group, *group.parents):
        if folder != GROUPS and GROUPS not in folder.parents:
            break
        limit, used = _number(folder / "memory.max"), _number(folder / "memory.current")
        if limit and used is not None:
            files = _number(folder / "memory.stat", "file") or 0
            most = _number(folder / "memory.swap.max")
            taken = _number(folder / "memory.swap.current") or 0
            more = spare if most is None else min(spare, max(0, most - taken))
            found.append(Room(limit - used + files + more, limit))
    return found


def free() -> int:
    """The bytes that builds can take, or none if this system does not say it."""
    return max(0, min((room.left for room in rooms()), default=0))


def is_short() -> bool:
    return any(room.left < min(SHORT, room.total * SHARE) for room in rooms(swap=True))


def is_tight() -> bool:
    return any(room.left < min(TIGHT, room.total * TIGHT_SHARE) for room in rooms(swap=True))


def descendants(root: int) -> dict[int, Process]:
    """The processes that this one started, and those that they did."""
    found: dict[int, Process] = {}
    children: dict[int, list[int]] = {}
    page = os.sysconf("SC_PAGE_SIZE")
    for folder in PROC.glob("[0-9]*"):
        try:
            said = (folder / "stat").read_text(errors="replace")
            name = said[said.index("(") + 1 : said.rindex(")")]
            rest = said[said.rindex(")") + 2 :].split()
            work = int(rest[11]) + int(rest[12])
            found[int(folder.name)] = Process(name, int(rest[21]) * page, int(rest[1]), work)
            children.setdefault(int(rest[1]), []).append(int(folder.name))
        except (OSError, ValueError, IndexError):
            continue  # it ended
    mine: dict[int, Process] = {}
    waiting = list(children.get(root, ()))
    while waiting:
        pid = waiting.pop()
        if pid not in mine:
            mine[pid] = found[pid]
            waiting += children.get(pid, ())
    return mine


def stop_largest(root: int) -> Process | None:
    """Stop the largest compiler that this process started, and say which it was."""
    large = {
        pid: one
        for pid, one in descendants(root).items()
        if one.size >= MIN_SIZE and one.name.startswith(_COMPILERS)
    }
    if not large:
        return None
    pid = max(large, key=lambda one: large[one].size)
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        return None  # it ended
    return large[pid]


class Unit(NamedTuple):
    """A compiler with all that it started: a rustc waits for its linker, so they stop together."""

    pids: tuple[int, ...]
    size: int
    work: int


def units(running: dict[int, Process]) -> dict[int, Unit]:
    """The compilers that no other compiler started."""

    def first(pid: int) -> int | None:
        top = None
        while pid in running:
            if running[pid].name.startswith(_COMPILERS):
                top = pid
            pid = running[pid].parent
        return top

    whose: dict[int, list[int]] = {}
    for pid in running:
        if (top := first(pid)) is not None:
            whose.setdefault(top, []).append(pid)
    return {
        top: Unit(
            tuple(sorted(pids)),
            sum(running[p].size for p in pids),
            sum(running[p].work for p in pids),
        )
        for top, pids in whose.items()
    }


class Turns:
    """Which compilers wait, for the memory that another one will give back."""

    def __init__(self) -> None:
        self.waiting: dict[int, tuple[int, ...]] = {}
        self.work, self.since = -1, 0.0
        self.useful = True

    def _send(self, pids: Iterable[int], what: signal.Signals) -> None:
        for pid in pids:
            with contextlib.suppress(OSError):
                os.kill(pid, what)

    def resume(self, top: int) -> None:
        self._send(self.waiting.pop(top), signal.SIGCONT)

    def resume_all(self) -> None:
        for top in list(self.waiting):
            self.resume(top)

    def look(self, tight: bool, now: float) -> bool:
        """One more waits, or one less. Whether one began to."""
        there = units(descendants(os.getpid()))
        for top in [top for top in self.waiting if top not in there]:
            self.resume(top)  # it ended, and what it started may not have
        large = {top: unit for top, unit in there.items() if unit.size >= MIN_SIZE}
        active = [top for top in large if top not in self.waiting]
        if self.waiting:
            work = sum(large[top].work for top in active)
            if work != self.work:
                self.work, self.since = work, now
            if active and now - self.since > STUCK:
                self.useful = False  # it may be waiting for one of those that wait for it
                self.resume_all()
                return False
            if not active or not tight:  # the nearest to its end
                self.work, self.since = -1, now
                self.resume(max(self.waiting, key=lambda top: there[top].size))
            elif len(active) == 1:
                return False
        if tight and self.useful and len(active) > 1:
            top = min(active, key=lambda one: large[one].size)
            self.waiting[top] = large[top].pids
            self.work, self.since = -1, now
            self._send(large[top].pids, signal.SIGSTOP)
            return True
        return False


@contextlib.contextmanager
def watched(say: Callable[[str], None], every: float = EVERY) -> Iterator[None]:
    """Keep the memory from ending, for as long as this lasts."""
    end, turns = Event(), Turns()

    def watch() -> None:
        before = told = False
        while not end.wait(every):
            tight = is_tight()
            if (tight or turns.waiting) and turns.look(tight, time.monotonic()) and not told:
                told = True
                say("little memory is left: the largest compiler goes on, and the others wait")
            now = is_short()
            # Twice in a row: a linker can take much for a moment
            if now and before and (one := stop_largest(os.getpid())):
                size = one.size // (1024 * 1024)
                say(f"the memory was about to end: stopped {one.name}, the largest ({size} MB)")
                now = False
            before = now

    thread = Thread(target=watch, daemon=True)
    thread.start()
    try:
        yield
    finally:
        end.set()
        thread.join()
        turns.resume_all()
