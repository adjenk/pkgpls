import shutil
import subprocess
import time

import pytest

from pkgpls import tried


@pytest.mark.parametrize(
    ("said", "told"),
    [
        ("noise\npkgpls-ran its own example watcher \n", "its own example watcher ran"),
        (
            "pkgpls-not plot: x must be positive \n",
            "its own example stops, plot: x must be positive",
        ),
        ("pkgpls-not plot: there is no package called 'ggplot2'\n", ""),
        ("", ""),
    ],
)
def test_the_example_of_a_project_of_r_says_how_it_ended(monkeypatch, said, told):
    monkeypatch.setattr(tried, "_said", lambda argv, name, folder: (0, said))
    assert tried.tried("cran", "watcher") == told


@pytest.mark.parametrize(
    ("ends", "told"),
    [
        (
            [(0, "1..2\nok"), (0, "1..0 # SKIP"), (0, "ok")],
            "2 of the 3 files of its own tests ran and pass",
        ),
        ([(0, "ok"), (124, "")], "1 of the 3 files of its own tests ran and pass"),
        ([(0, "ok"), (1, "not ok")], "t/2.t of its own tests fails"),
        ([(124, "")], ""),
    ],
)
def test_the_tests_of_a_perl_module_are_run_where_it_was_built(monkeypatch, tmp_path, ends, told):
    monkeypatch.setattr(tried.Path, "home", lambda: tmp_path)
    left = iter(ends)
    monkeypatch.setattr(tried, "_said", lambda *said: next(left))
    assert tried.tried("cpan", "Game::Brandubh") == ""  # it came from the distribution
    built = tmp_path / ".cpanm/work/1/Game-Brandubh-0.03"
    (built / "blib/lib/Game").mkdir(parents=True)
    (built / "blib/lib/Game/Brandubh.pm").touch()
    (built / "t").mkdir()
    for name in "123":
        (built / f"t/{name}.t").touch()
    assert tried.tried("cpan", "Game::Brandubh") == told


def test_what_takes_long_is_stopped_with_what_it_started(tmp_path):
    start = time.monotonic()
    code, _ = tried._said(["sh", "-c", "sleep 30 & sleep 30"], "x", tmp_path, 0.3)
    assert code == 124 and time.monotonic() - start < 5


def test_nothing_is_said_of_what_brings_nothing_to_run():
    assert tried.tried("gem", "pg") == ""
    assert "watcher" in tried.manual("cran", "watcher")


@pytest.mark.skipif(not shutil.which("perl"), reason="it runs perl")
def test_the_manual_of_a_perl_module_is_found():
    if subprocess.run(["perl", "-MFile::Spec", "-e", "1"], check=False).returncode:
        pytest.skip("this perl has no modules")
    assert "File/Spec.p" in tried.manual("cpan", "File::Spec")
    assert tried.manual("cpan", "No::Such::Module") == ""
