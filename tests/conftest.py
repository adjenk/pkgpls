import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))


@pytest.fixture(autouse=True)
def _hook_is_on(monkeypatch, tmp_path_factory):
    """The hook may be turned off on this machine, for a comparison of agents."""
    from pkgpls import hook

    monkeypatch.setattr(hook, "OFF", tmp_path_factory.getbasetemp() / "hook-is-on")
