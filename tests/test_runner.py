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
        self.loads = {}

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
        return runner.run(
            command,
            DEBIAN,
            install=install,
            execute=self.execute,
            check=self.check,
            load=lambda python, project: self.loads.pop(project, "") if self.loads else "",
        )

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


def test_one_project_that_cannot_be_built_does_not_stop_the_others():
    class Pip(Machine):
        def execute(self, argv, log):
            self.calls.append(list(argv))
            return 1 if "pyhdf" in argv else 0

    machine = Pip({})
    report = machine.run(["pip", "install", "--no-binary", "sdbus,pyhdf", "sdbus", "pyhdf", "-q"])
    assert report.worked == ["pypi:sdbus"] and list(report.failed) == ["pypi:pyhdf"]
    assert report.code == 1
    assert machine.calls[-2:] == [
        ["pip", "install", "--no-binary", "sdbus,pyhdf", "sdbus", "-q"],
        ["pip", "install", "--no-binary", "sdbus,pyhdf", "pyhdf", "-q"],
    ]


def test_what_this_release_does_not_package_is_told_for_what_failed():
    leap = find_distro("opensuse:16.0")
    report = runner.run(
        ["pip", "install", "--no-binary", ":all:", "pyhdf"],
        leap,
        install=False,
        execute=lambda argv, log: 1,
        check=lambda names: [Check(name, OFFICIAL) for name in names],
    )
    assert report.not_packaged == {"pypi:pyhdf": ["libhdf4-alt-dev"]}


def test_what_was_built_must_also_load():
    machine = Machine({})
    machine.loads = {"psycopg2": "ImportError: libzbar.so.0: cannot open shared object file"}
    report = machine.run(["/usr/bin/python3", "-m", *PIP])
    assert "libzbar0t64" in report.installed and not report.not_loading

    machine.loads = {"psycopg2": "ModuleNotFoundError: No module named 'numpy'"}
    report = machine.run(["/usr/bin/python3", "-m", *PIP])
    assert "numpy" in report.not_loading["pypi:psycopg2"]


def test_a_missing_python_project_is_not_blamed_on_the_system():
    leap = find_distro("opensuse:16.0")

    def report(error):
        return runner.run(
            ["/usr/bin/python3", "-m", "pip", "install", "--no-binary", ":all:", "pybigwig"],
            leap,
            install=False,
            execute=lambda argv, log: 0,
            check=lambda names: [Check(name, OFFICIAL) for name in names],
            load=lambda python, project: error,
        )

    assert not report("ModuleNotFoundError: No module named 'numpy'").not_packaged
    assert report("OSError: libBigWig is not here").not_packaged


def test_loading_imports_what_the_project_installed(tmp_path):
    import sys

    assert runner._load(sys.executable, "pytest") == ""
    assert "PackageNotFoundError" in runner._load(sys.executable, "no-such-project")
    assert runner._load(str(tmp_path / "python"), "pytest") == ""


@pytest.mark.parametrize(
    ("command", "python"),
    [
        (["/usr/bin/python3", "-m", "pip"], "/usr/bin/python3"),
        (["pip", "install"], ""),  # some Python of the PATH
        (["/nowhere/bin/pip", "install"], ""),
        (["make"], ""),
    ],
)
def test_the_python_of_a_pip_is_the_one_beside_it(command, python):
    assert runner._python_of(command) == python


def test_how_to_make_it_load_is_told_only_if_it_does_not():
    command = ["/usr/bin/python3", "-m", "pip", "install", "--no-binary", ":all:", "xmlsec"]
    assert not Machine({}).run(command).advice

    machine = Machine({})
    machine.loads = {"xmlsec": "InternalError: lxml & xmlsec libxml2 library version mismatch"}
    assert "same libxml2" in " ".join(machine.run(command).advice)
    # Nobody could look: the Python of this pip is not known
    assert "same libxml2" in " ".join(Machine({}).run(["pip", *command[3:]]).advice)


@pytest.mark.parametrize(
    ("top", "inner", "error"),
    [
        ("", "", ""),
        ("", "import tkinter_absent", ""),  # Pillow's module for Tk windows
        ("import numpy_absent", "", "No module named 'numpy_absent'"),
        ("", "raise ImportError('libz.so.9: cannot open')", "libz.so.9"),
    ],
)
def test_an_optional_inner_module_is_not_a_failure(tmp_path, top, inner, error):
    import subprocess
    import sys

    package = tmp_path / "proj"
    package.mkdir()
    (package / "__init__.py").write_text(top)
    # The script goes by the installed files; Python does not load a .so of another ABI, so that
    # what is imported is the module beside it
    (package / "_native.other-abi.so").touch()
    (package / "_native.py").write_text(inner)
    info = tmp_path / "proj-1.dist-info"
    info.mkdir()
    (info / "METADATA").write_text("Metadata-Version: 2.1\nName: proj\nVersion: 1\n")
    (info / "RECORD").write_text("proj/__init__.py,,\nproj/_native.other-abi.so,,\n")
    script = f"import sys; sys.path.insert(0, {str(tmp_path)!r})\n" + runner._IMPORTS
    done = subprocess.run(
        [sys.executable, "-c", script, "proj"], capture_output=True, text=True, check=False
    )
    assert bool(done.returncode) == bool(error) and error in done.stderr
