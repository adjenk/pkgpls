import pytest

from pkgpls import runner
from pkgpls.distro import find_distro
from pkgpls.verify import NOT_FOUND, OFFICIAL, THIRD_PARTY, Check

DEBIAN = find_distro("debian:13")
PIP = ["pip", "install", "--no-binary", "psycopg2", "psycopg2"]


class Machine:
    """A system that lacks packages, and says so one at a time as builds do."""

    def __init__(self, lacks, verdict=OFFICIAL):
        self.lacks, self.verdict, self.calls = dict(lacks), verdict, []

    def execute(self, argv, log):
        self.calls.append(list(argv))
        if "apt-get" in argv:
            self.lacks = {p: e for p, e in self.lacks.items() if p not in argv}
            return 0
        if self.lacks:
            log.write(next(iter(self.lacks.values())).encode() + b"\n")
            log.flush()
            return 1
        return 0

    def check(self, names):
        return [Check(name, self.verdict) for name in names]

    def run(self, command, install=True):
        return runner.run(command, DEBIAN, install=install, execute=self.execute, check=self.check)

    @property
    def installs(self):
        return [call for call in self.calls if "install" in call and "apt-get" in call]


ZLIB = {"zlib1g-dev": "fatal error: zlib.h: No such file or directory"}
CURL = {"libgsl-dev": "fatal error: gsl/gsl_math.h: No such file or directory"}


@pytest.fixture(autouse=True)
def _root(monkeypatch):
    monkeypatch.setattr(runner, "is_root", lambda: True)


def test_it_installs_what_each_failure_lacks_until_the_command_works():
    machine = Machine(ZLIB | CURL)
    report = machine.run(["make"])
    assert (report.code, report.rounds) == (0, 3)
    assert report.installed == ["zlib1g-dev", "libgsl-dev"]


def test_without_install_nothing_is_installed():
    machine = Machine(ZLIB)
    report = machine.run(["make"], install=False)
    assert report.code == 1 and report.wanted == ["zlib1g-dev"]
    assert machine.calls == [["make"]]


@pytest.mark.parametrize("verdict", [THIRD_PARTY, NOT_FOUND])
def test_only_the_distributions_own_packages_are_installed(verdict):
    machine = Machine(ZLIB, verdict)
    report = machine.run(["make"])
    assert report.code == 1 and not machine.installs
    assert [check.package for check in report.refused] == ["zlib1g-dev"]


def test_it_stops_when_the_package_does_not_help():
    machine = Machine({"another": ZLIB["zlib1g-dev"]})
    report = machine.run(["make"])
    assert report.code == 1 and report.rounds == 2 and len(machine.installs) == 1


def test_a_failed_install_is_told_and_the_command_still_gets_its_try(monkeypatch):
    machine = Machine({"none": "assertion failed"})
    monkeypatch.setattr(runner, "_install", lambda *_: 100)
    report = machine.run(PIP)
    assert (report.code, report.rounds) == (1, 1)
    assert "package manager failed" in report.stopped and not report.installed


def test_a_failure_that_lacks_nothing_is_not_repeated():
    machine = Machine({"none": "assertion failed: 1 == 2"})
    assert machine.run(["make"]).rounds == 1


def test_pip_from_source_gets_its_packages_before_the_first_try():
    machine = Machine({"libpq-dev": "Error: pg_config executable not found."})
    report = machine.run(PIP)
    assert (report.code, report.rounds) == (0, 1) and "libpq-dev" in report.installed


@pytest.mark.parametrize(
    ("command", "projects"),
    [
        (PIP, ["pypi:psycopg2"]),
        (["python3", "-m", "pip", "install", "--no-binary=:all:", "lxml==5.1"], ["pypi:lxml"]),
        (["/v/bin/pip", "install", "--no-binary", "a", "-i", "x", "Pillow[xmp]"], ["pypi:pillow"]),
        (["pip", "install", "psycopg2"], []),  # a wheel, if there is one
        (["make", "install"], []),
    ],
)
def test_what_pip_builds_is_read_from_its_command(command, projects):
    assert runner.projects_of(command) == projects


def test_without_root_sudo_never_waits_for_a_password(monkeypatch):
    monkeypatch.setattr(runner, "is_root", lambda: False)
    machine = Machine(ZLIB)
    machine.run(["make"])
    assert machine.installs[0][:2] == ["sudo", "-n"]


def test_the_command_line(capsys, monkeypatch):
    from pkgpls import cli

    monkeypatch.setattr(cli, "host_distro_id", lambda: "debian:13")
    assert cli.main(["run", "--", "sh", "-c", "exit 0"]) == 0
    assert "worked after 1 rounds" in capsys.readouterr().out
    assert cli.main(["run", "--", "sh", "-c", "echo broken; exit 3"]) == 3
    out = capsys.readouterr().out
    assert "broken" in out and "failed with 3" in out
