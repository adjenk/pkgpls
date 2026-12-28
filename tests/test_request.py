"""Which release a log is from is in the person's request, which the hook reads."""

import io
import json

import pytest

from pkgpls import hook
from pkgpls.request import releases_asked, releases_in


@pytest.mark.parametrize(
    ("text", "releases"),
    [
        ("é da nossa imagem debian:13", ["debian:13"]),
        ("debian:12, fedora:45 e opensuse/leap:16.0", ["debian:12", "fedora:45", "opensuse:16.0"]),
        ("Ubuntu 22.04 LTS and Alpine 3.25", ["ubuntu:22.04", "alpine:3.25"]),
        ("opensuse/tumbleweed or trixie", ["tumbleweed", "debian:13"]),
        ("Rocky Linux 9 is RHEL 9", ["rhel:9"]),
        ("debian, with python 3.12", []),  # which Debian?
        ("the arch of the processor, void main, fedora 400", []),
    ],
)
def test_the_releases_a_request_names(text, releases):
    assert releases_in(text) == releases


def test_the_last_thing_a_person_said_is_read(tmp_path):
    result = {"role": "user", "content": [{"type": "tool_result", "content": "FROM fedora:45"}]}
    lines = [
        {"type": "user", "message": {"role": "user", "content": "a ubuntu:22.04 image"}},
        {"type": "user", "message": {"role": "user", "content": "no, debian:13"}},
        {"type": "user", "isMeta": True, "message": {"role": "user", "content": "alpine:3.25"}},
        {"type": "user", "message": result},
        {"type": "assistant", "message": {"role": "assistant", "content": "fedora:44, user"}},
    ]
    path = tmp_path / "session.jsonl"
    path.write_text("cut line\n" + "\n".join(map(json.dumps, lines)))
    assert releases_asked({"transcript_path": str(path)}) == ["debian:13"]
    codex = {"role": "user", "content": [{"type": "input_text", "text": "in fedora:45"}]}
    path.write_text(json.dumps({"type": "response_item", "payload": codex}))
    assert releases_asked({"transcript_path": str(path)}) == ["fedora:45"]


@pytest.mark.parametrize("path", [None, "", "/nowhere/at/all", "/dev/null", "/"])
def test_no_record_of_the_session_names_nothing(path):
    assert releases_asked({"transcript_path": path}) == []


ERROR = "x.c:1:10: fatal error: zlib.h: No such file or directory\n"


def answer(command, request, monkeypatch, capsys):
    monkeypatch.setattr(hook, "host_distro_id", lambda: "ubuntu:24.04")
    monkeypatch.setattr(hook, "verify", lambda packages: [])
    monkeypatch.setattr(hook, "only_read", lambda command, output, failed: False)
    payload = {
        "hook_event_name": "PostToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": command},
        "tool_response": {"stdout": ERROR, "stderr": ""},
        "lastUserInput": request,
    }
    hook.main(io.StringIO(json.dumps(payload)))
    return json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]


def test_a_log_that_is_read_is_answered_for_the_release_of_the_request(monkeypatch, capsys):
    said = answer("ls; cat build.log 2>&1 | head", "CI in fedora:45", monkeypatch, capsys)
    assert "dnf install -y zlib" in said and "apt-get" not in said


def test_a_command_that_ran_here_is_answered_for_this_machine(monkeypatch, capsys):
    said = answer("gcc x.c", "later it goes to fedora:45", monkeypatch, capsys)
    assert "On ubuntu:24.04" in said and "dnf" not in said


def test_a_log_with_no_release_in_the_request_is_answered_for_this_machine(monkeypatch, capsys):
    assert "On ubuntu:24.04" in answer("cat build.log", "what is this?", monkeypatch, capsys)
