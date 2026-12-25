import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))


@pytest.fixture(autouse=True)
def _hook_is_on(monkeypatch, tmp_path_factory):
    """The hook may be turned off on this machine, for a comparison of agents."""
    from pkgpls import hook

    monkeypatch.setattr(hook, "OFF", tmp_path_factory.getbasetemp() / "hook-is-on")


@pytest.fixture
def takes_linear_time():
    """Whether a text is read in these seconds or, on a machine that is busy with something else,
    at least in twice the time of its half, where a pattern that goes back takes four times."""

    def seconds(read, text):
        start = time.process_time()
        read(text)
        return time.process_time() - start

    def check(read, text, limit):
        if seconds(read, text) < limit:
            return True
        half = min(seconds(read, text[: len(text) // 2]) for _ in range(3))
        return min(seconds(read, text) for _ in range(3)) < min(3 * half, 10 * limit)

    return check
