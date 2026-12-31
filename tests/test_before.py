import json
import subprocess
from pathlib import Path

import pytest

from pkgpls import before, hook
from pkgpls.distro import find_distro

DEBIAN, LEAP = find_distro("debian:13"), find_distro("opensuse:16.0")


def index(*packages, provides=""):
    """apt with only these packages, or with every one it is asked for."""

    def run(argv):
        if argv[1] == "showpkg":
            return provides
        there = [n for n in argv[2:] if not packages or n in packages]
        source = "        500 https://deb.debian.org/debian trixie/main amd64 Packages"
        return "".join(
            f"{n}:\n  Installed: (none)\n  Candidate: 1.0\n     1.0 500\n{source}\n" for n in there
        )

    return run


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("apt-get install -y gcc g++", ("apt", ["gcc", "g++"])),
        ("apt-get update -qq >/dev/null; sudo apt install gcc 2>&1 | tail -5", ("apt", ["gcc"])),
        ("cd /x && DEBIAN_FRONTEND=noninteractive apt-get -y install gcc", ("apt", ["gcc"])),
        ("sudo -E dnf install -y gcc && make", ("dnf", ["gcc"])),
        ("zypper -n in --no-recommends gcc", ("zypper", ["gcc"])),
        ("pacman -S --noconfirm gcc", ("pacman", ["gcc"])),
        # What is not a plain name is left to the package manager
        ("apt-get install $PACKAGES ./a.deb gcc=4:14 libc6:i386 'lib*'", ("apt", [])),
        ("dnf install @development-tools 'pkgconfig(zlib)' /usr/bin/cc", ("dnf", [])),
        # Another place to install from
        ("apt-get install -t trixie-backports gcc", ("", [])),
        ("dnf install --enablerepo=crb gcc", ("", [])),
        ("add-apt-repository ppa:x/y && apt-get install y", ("", [])),
        ("dnf install -y epel-release && dnf install -y y", ("", [])),
        # No install at all
        ("apt-cache search gcc", ("", [])),
        ("pip install psycopg2", ("", [])),
        ("echo 'apt-get install gcc'", ("", [])),
        ("apt-get install", ("apt", [])),
        ("make install", ("", [])),
    ],
)
def test_only_plain_names_of_an_install_are_read(command, expected):
    assert before.to_install(command) == expected


def test_a_name_that_is_not_there_is_missing():
    assert before.missing(["gcc", "libx-devel"], "apt", index("bash", "gcc")) == ["libx-devel"]


def test_without_an_index_nothing_is_said():
    # A new container, before the first apt-get update
    assert before.missing(["gcc"], "apt", index("other")) == []


@pytest.mark.parametrize(
    ("manager", "packages", "provided"),
    [
        (
            "apt",
            index("bash")(["apt-cache", "policy", "bash"]),
            "Package: awk\nVersions: \n\nReverse Provides: \nmawk 1.3.4 (= )\n",
        ),
        ("dnf", "bash\n", "gawk-0:5.3.2-1.fc45.x86_64\n"),
        (
            "zypper",
            "S  | Name | Summary | Type\n---+--\ni+ | bash | The shell | package\n",
            "S | Name | Summary | Type\n--+--\n  | gawk | GNU awk | package\n",
        ),
        ("pacman", "bash\n", "gawk\n"),
    ],
)
def test_what_a_package_provides_is_not_missing(manager, packages, provided):
    nothing = {"apt": "Reverse Provides: \n", "zypper": "No matching items found.\n"}

    def run(argv, answer=provided):
        asks = argv[: len(before._PROVIDES[manager])] == before._PROVIDES[manager]
        return answer if asks else packages

    assert before.missing(["awk"], manager, run) == []
    empty = nothing.get(manager, "")
    assert before.missing(["awk"], manager, lambda argv: run(argv, empty)) == ["awk"]


def test_several_absent_names_are_one_question_when_nothing_provides_them():
    asked = []

    def run(argv):
        asked.append(argv)
        return "Package: x\nReverse Provides: \nPackage: y\nReverse Provides: \n"

    apt = index("bash")
    answers = lambda argv: run(argv) if argv[1] == "showpkg" else apt(argv)  # noqa: E731
    assert before.missing(["x", "y"], "apt", answers) == ["x", "y"]
    assert len(asked) == 1


def test_dnf_is_asked_who_provides_any_of_them():
    asked = []

    def run(argv):
        asked.append(argv)
        return "bash\n" if "--qf" in argv else ""

    assert before.missing(["pkgconfig", "webserver"], "dnf", run) == ["pkgconfig", "webserver"]
    # Two words would be "provides the first and is called the second", which nothing is
    assert asked[-1][-2:] == ["--whatprovides", "pkgconfig,webserver"]


def test_the_name_here_of_a_package_from_another_distribution():
    [line] = before.right_names(["zlib-devel"], DEBIAN, "apt", index("zlib1g-dev"))
    assert line == "- zlib-devel: here it is zlib1g-dev"


def test_where_a_package_exists_when_it_does_not_here():
    [line] = before.right_names(["libopenslide-dev"], LEAP, "apt", index("bash"))
    assert "no package known in opensuse:16.0 with what it has" in line and "debian:13" in line


def test_names_that_look_like_it_are_offered_only_if_they_exist():
    # An agent asked Debian 13 for ImageMagick 6's name
    name = "libmagickwand-6.q16-dev"
    [line] = before.right_names([name], DEBIAN, "apt", index("libmagickwand-7.q16-dev"))
    assert "libmagickwand-7.q16-dev" in line
    assert "libmagickwand-7" not in before.right_names([name], DEBIAN, "apt", index("bash"))[0]


def test_a_name_that_looks_like_it_is_the_same_library():
    [line] = before.right_names(["libsystemd-devel"], LEAP, "apt", index())
    assert line.endswith("Names that look like it: systemd-devel")
    # HDF5 is not a newer HDF4
    assert before.right_names(["hdf4-devel"], LEAP, "apt", index()) == [
        "- hdf4-devel: unknown here"
    ]


@pytest.fixture
def ask(monkeypatch, tmp_path):
    monkeypatch.setattr(before, "package_manager", lambda: "apt")

    def ask(command, packages=("bash", "gcc", "zlib1g-dev"), session="s"):
        payload = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "session_id": session,
            "tool_input": {"command": command},
        }
        return before.answer(payload, "debian:13", run=index(*packages), folder=tmp_path / "seen")

    return ask


def test_an_install_that_would_fail_is_stopped_with_the_right_name(ask):
    out = ask("apt-get install -y gcc zlib-devel")["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny"
    assert "zlib-devel: here it is zlib1g-dev" in out["permissionDecisionReason"]


def test_the_same_command_again_goes_through(ask):
    assert ask("apt-get install zlib-devel")
    assert ask("apt-get install zlib-devel") is None
    assert ask("apt-get install zlib-devel", session="another")


def test_a_right_install_is_not_touched(ask):
    assert ask("apt-get install -y gcc zlib1g-dev") is None


def test_another_package_managers_command_is_not_judged(ask):
    assert ask("dnf install zlib-devel") is None


def test_when_it_cannot_remember_it_does_not_stop(monkeypatch, tmp_path):
    (tmp_path / "file").write_text("")
    assert not before._first_time("s", "c", tmp_path / "file")


def test_the_hook_leaves_installs_in_containers_alone(monkeypatch):
    monkeypatch.setattr(before, "answer", lambda *a, **k: pytest.fail("asked"))
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash"}
    command = "docker run debian apt-get install zlib-devel"
    assert hook._answer(payload | {"tool_input": {"command": command}}) is None


def test_the_plugin_starts_python_only_for_installs(tmp_path):
    """Every command of the agent waits for this hook."""
    plugin = json.loads(Path(".claude-plugin/plugin.json").read_text())
    [entry] = plugin["hooks"]["PreToolUse"]
    fake = tmp_path / "pkgpls-hook"
    fake.write_text("#!/bin/sh\necho called; cat\n")
    fake.chmod(0o755)

    def run(text):
        return subprocess.run(
            ["/bin/sh", "-c", entry["hooks"][0]["command"]],
            input=text,
            capture_output=True,
            text=True,
            env={"PATH": f"{tmp_path}:/usr/bin:/bin", "HOME": str(tmp_path)},
        ).stdout

    assert run('{"command": "ls -la"}') == ""
    assert run('{"command": "sleep 240; cat out"}').startswith("called")  # see before.py
    text = '{"command": "apt-get install \\"a\\\\nb\\" $HOME `id`"}'
    assert run(text) == f"called\n{text}"


def test_an_install_of_many_recommended_packages_is_stopped_once(monkeypatch, tmp_path):
    monkeypatch.setattr(before, "package_manager", lambda: "apt")
    asked = []

    def run(argv):
        if argv[0] != "apt-get":
            return index("bash", "r-base")(argv)
        asked.append(argv)
        assert "--print-uris" in argv  # apt only counts
        return "'http://deb.debian.org/x_1_all.deb' x_1_all.deb 9 SHA256:0\n" * (
            180 if "--no-install-recommends" in argv else 1536
        )

    def ask(command):
        payload = {"session_id": "s", "tool_input": {"command": command}}
        return before.answer(payload, "debian:13", run=run, folder=tmp_path / "seen")

    out = ask("apt-get install -y r-base")["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny"
    assert "1536 packages, and 1356 of them, 0 MB, are" in out["permissionDecisionReason"]
    assert "it brings 180" in out["permissionDecisionReason"]
    assert ask("apt-get install -y r-base") is None  # sent again, they are wanted
    asked.clear()
    assert ask("apt-get install -y --no-install-recommends r-base") is None and not asked


def test_a_few_recommended_packages_that_are_large_are_said_too():
    def run(argv):
        few = 250 if "--no-install-recommends" in argv else 363
        return "'http://deb.debian.org/x_1_all.deb' x_1_all.deb 900000 SHA256:0\n" * few

    said = before.recommended("apt install r-base", ["r-base"], "apt", run)
    assert "it brings 363 packages, and 113 of them, 102 MB, are only recommended" in said


def test_an_install_of_a_few_packages_is_not_stopped_for_the_recommended_ones():
    few = "'http://deb.debian.org/x_1_all.deb' x_1_all.deb 9 SHA256:0\n" * 40
    assert before.recommended("apt install gcc", ["gcc"], "apt", lambda argv: few) == ""
    assert before.recommended("dnf install gcc", ["gcc"], "dnf", lambda argv: few * 9) == ""


NONE = ("an index without bash is no index",)


def test_an_update_and_an_install_in_one_command_are_parted_where_there_is_no_index(ask):
    both = "apt-get update && apt-get install -y gcc"
    told = ask(both, packages=NONE)["hookSpecificOutput"]["permissionDecisionReason"]
    assert "Run `apt-get update` alone" in told and "--no-install-recommends" in told
    assert ask(both, packages=NONE) is None  # sent again, it goes
    for command, packages in (
        (both, ("bash", "gcc")),  # the index is here, and was asked
        ("apt-get install -y gcc", NONE),
        ("apt-get update && apt-get install -y --no-install-recommends gcc", NONE),
    ):
        assert ask(command, packages=packages, session=command) is None


def test_one_that_looks_at_a_get_is_told_once_how_to_wait_for_it(tmp_path, monkeypatch):
    def asks(command, session="s"):
        payload = {"session_id": session, "tool_input": {"command": command}}
        said = before.answer(payload, "debian:13", run=index(), folder=tmp_path / "seen")
        return said["hookSpecificOutput"]["permissionDecisionReason"] if said else ""

    monkeypatch.setattr(before, "at_work", lambda: None)
    assert asks("tail /tmp/pkgpls-get-a.log") == ""
    monkeypatch.setattr(before, "at_work", lambda: (7, 1.0))
    assert asks("pkgpls wait") == asks("cat README.md") == asks("ls | sleep 1") == ""
    assert "pkgpls wait" in asks("tail -5 /root/.cpanm/work/1.2/build.log")
    assert asks("ps -ef | tail") == ""  # it was told, and can have its reason
    assert "pkgpls wait" in asks("ps -ef | tail", session="another")
    monkeypatch.setattr(before, "at_work", lambda: (8, 1.0))
    assert "pkgpls wait" in asks("tail /tmp/pkgpls-get-b.log")
