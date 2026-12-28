"""import ldap is python-ldap on PyPI, and the hook says so."""

import io
import json

import pytest

from pkgpls import hook, pymodules
from pkgpls.verify import Check


@pytest.fixture(autouse=True)
def machine(monkeypatch):
    monkeypatch.setattr(hook, "host_distro_id", lambda: "ubuntu:24.04")
    monkeypatch.setattr(hook, "is_root", lambda: False)
    monkeypatch.setattr(hook, "only_read", lambda command, output, failed: False)
    monkeypatch.setattr(hook, "verify", lambda names: [Check(name, "official") for name in names])
    monkeypatch.setattr(pymodules, "_is_here", lambda module: module == "yaml")
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)


def said(path, module, command="python3 app.py", capsys=None):
    output = (
        f'Traceback (most recent call last):\n  File "{path}", line 1, in <module>\n'
        f"ModuleNotFoundError: No module named '{module}'\n"
    )
    payload = {
        "hook_event_name": "PostToolUseFailure",
        "tool_name": "Bash",
        "tool_input": {"command": command},
        "error": output,
        "cwd": str(path.parent),
    }
    hook.main(io.StringIO(json.dumps(payload)))
    out = capsys.readouterr().out
    return json.loads(out)["hookSpecificOutput"]["additionalContext"] if out else ""


@pytest.mark.parametrize(
    ("module", "project"),
    [
        ("ldap", "python-ldap"),
        ("serial", "pyserial"),
        ("cv2", "opencv-python"),
        ("numpy", "numpy"),
        ("Crypto", "pycryptodome"),
        ("yaml", "pyyaml"),
        ("MySQLdb", "mysqlclient"),
    ],
)
def test_the_map_has_the_project_and_not_the_import(module, project):
    assert pymodules.known_as(module)[0] == project


def test_all_the_imports_of_the_file_are_answered(tmp_path, capsys):
    app = tmp_path / "app.py"
    app.write_text(
        "import os, ldap\nimport usb.core\nimport yaml\nimport beside\nfrom . import x\n"
        "try:\n    import magic\nexcept ImportError:\n    magic = None\n"
    )
    (tmp_path / "beside.py").touch()
    text = said(app, "ldap", capsys=capsys)
    assert "--no-install-recommends python3-ldap python3-usb\n" in text
    assert "pip install python-ldap pyusb\n" in text


@pytest.mark.parametrize("command", [".venv/bin/python app.py", "uv run app.py"])
def test_in_a_virtual_environment_the_answer_is_pip(command, tmp_path, capsys):
    (tmp_path / "app.py").write_text("import ldap\n")
    text = said(tmp_path / "app.py", "ldap", command, capsys)
    assert "pip install python-ldap" in text and "apt-get" not in text


def test_a_package_that_is_not_the_distributions_is_not_offered(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(hook, "verify", lambda names: [Check(n, "third-party") for n in names])
    (tmp_path / "app.py").write_text("import ldap\n")
    text = said(tmp_path / "app.py", "ldap", capsys=capsys)
    assert "apt-get" not in text and "python-ldap" in text


def test_a_module_that_nobody_knows_is_not_guessed(tmp_path, capsys):
    (tmp_path / "app.py").write_text("import my_own_thing\n")
    assert said(tmp_path / "app.py", "my_own_thing", capsys=capsys) == ""


def test_a_file_that_does_not_parse_still_gets_the_first(tmp_path, capsys):
    (tmp_path / "app.py").write_text("import ldap\nprint 'old'\n")
    assert "python-ldap" in said(tmp_path / "app.py", "ldap", capsys=capsys)
