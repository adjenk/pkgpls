"""PyTorch for a machine without a card."""

import sys

import pytest

from pkgpls import before, processor
from pkgpls.processor import OPTION, UV_OPTION


@pytest.fixture(autouse=True)
def _plain(monkeypatch, tmp_path):
    """x86_64 Linux, with no card, no setting and no PyTorch."""
    for name in processor._INDEXES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(processor.platform, "system", lambda: "Linux")
    monkeypatch.setattr(processor.platform, "machine", lambda: "x86_64")
    monkeypatch.setattr(processor, "_configured", lambda: False)
    monkeypatch.setattr(processor, "_is_there", lambda python, cwd: False)


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("pip install torch", (OPTION, "python3")),
        (
            "cd /x && .venv/bin/pip3 install -q 'torch>=2,<3' numpy 2>&1 | tail",
            (OPTION, ".venv/bin/python3"),
        ),
        ("sudo python3.12 -m pip install torchvision==0.31.0", (OPTION, "python3.12")),
        ("uv pip install torch", (UV_OPTION, "")),
        # It says where to take it from, or which build
        ("pip install torch --index-url https://download.pytorch.org/whl/cpu", ("", "")),
        ("pip install torch --extra-index-url=https://download.pytorch.org/whl/cu130", ("", "")),
        ("PIP_INDEX_URL=https://x.org pip install torch", ("", "")),
        ("pip install torch==2.16.0+cu130", ("", "")),
        ("pip install 'torch @ https://x.org/torch.whl'", ("", "")),
        ("uv pip install --torch-backend=auto torch", ("", "")),
        ("pip install --no-deps torch", ("", "")),
        # Not an install of it
        ("pip install torchmetrics numpy", ("", "")),
        ("pip download torch", ("", "")),
        ("apt-get install torch", ("", "")),
        ("echo pip install torch", ("", "")),
        ("pip install 'torch", ("", "")),
    ],
)
def test_only_a_plain_install_of_torch_is_judged(command, expected):
    assert processor.installs_torch(command) == expected


def test_a_card_is_known_by_its_driver_or_by_its_maker(tmp_path):
    assert not processor.has_card(tmp_path)
    device = tmp_path / "sys/bus/pci/devices/0000:01:00.0"
    device.mkdir(parents=True)
    (device / "vendor").write_text("0x8086\n")
    assert not processor.has_card(tmp_path)
    (device / "vendor").write_text("0x10de\n")
    assert processor.has_card(tmp_path)
    (device / "vendor").unlink()
    (tmp_path / "dev").mkdir()
    (tmp_path / "dev/dxg").touch()
    assert processor.has_card(tmp_path)


def test_nothing_is_said_where_it_would_not_help(monkeypatch, tmp_path):
    assert OPTION in processor.reason("pip install torch", root=tmp_path)
    for name, value in [
        ("_configured", lambda: True),
        ("_is_there", lambda python, cwd: True),
        ("has_card", lambda root: True),
    ]:
        with monkeypatch.context() as patch:
            patch.setattr(processor, name, value)
            assert processor.reason("pip install torch", root=tmp_path) == ""
    monkeypatch.setattr(processor.platform, "machine", lambda: "aarch64")
    assert processor.reason("pip install torch", root=tmp_path) == ""


def test_a_setting_of_pip_is_another_place(monkeypatch, tmp_path):
    monkeypatch.undo()
    config = tmp_path / "pip.conf"
    config.write_text("[global]\ntimeout = 9\n")
    assert not processor._configured([str(config), str(tmp_path / "none")])
    config.write_text("[global]\nindex-url = https://mirror.example.org/simple\n")
    assert processor._configured([str(config)])
    assert not processor._is_there(sys.executable + "-none", "")


def test_the_hook_stops_it_once(monkeypatch, tmp_path):
    monkeypatch.setattr(processor, "has_card", lambda root: False)
    payload = {"session_id": "s", "tool_input": {"command": "pip install torch"}}
    said = before.answer(payload, None, folder=tmp_path / "seen")["hookSpecificOutput"]
    assert said["permissionDecision"] == "deny" and OPTION in said["permissionDecisionReason"]
    assert before.answer(payload, None, folder=tmp_path / "seen") is None


@pytest.mark.parametrize(
    ("command", "small"),
    [
        ("pip install --no-binary sphericart-torch sphericart-torch", True),
        ("pip install --no-binary x x torch", True),
        ("pip install --index-url https://example.org/simple x", False),
        ("env PIP_INDEX_URL=https://pypi.org/simple pip install x", False),
        ("pip install x torch==2.16.0+cu130", False),
    ],
)
def test_the_small_pytorch_is_for_who_did_not_choose_another(monkeypatch, command, small):
    monkeypatch.setattr(processor, "has_card", lambda: False)
    assert processor.small_index(command.split()) == (processor.INDEX if small else "")
    monkeypatch.setattr(processor, "has_card", lambda: True)
    assert processor.small_index(command.split()) == ""
