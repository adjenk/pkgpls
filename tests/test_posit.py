import io
from email.message import Message

from pkgpls import posit
from pkgpls.distro import Distro


class Answer(io.BytesIO):
    def __init__(self, kind):
        super().__init__()
        self.headers = Message()
        self.headers["x-package-type"] = kind


def test_only_what_is_compiled_for_this_r_is_taken(monkeypatch):
    agents = set()

    def urlopen(asked, timeout):
        assert asked.get_method() == "HEAD"
        agents.add(asked.get_header("User-agent"))
        if "gone_" in asked.full_url:
            raise OSError("404")
        return Answer("binary" if "fw_1.2.tar.gz" in asked.full_url else "source")

    monkeypatch.setattr(posit.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(posit.platform, "machine", lambda: "x86_64")
    versions = {"fw": "1.2", "old": "3", "gone": "1"}
    assert posit.compiled("https://x", versions, "4.5.0-3+b1") == {"fw"}
    assert agents == {"R/4.5.0 R (4.5.0 x86_64-pc-linux-gnu x86_64 linux-gnu)"}
    assert posit.compiled("https://x", versions, "2:4.3.3-1") == {"fw"}
    assert posit.compiled("https://x", versions, "") == set()
    assert posit.compiled("", versions, "4.5.0") == set()


def test_a_system_that_posit_does_not_compile_for_has_no_repository():
    assert posit.repository(Distro("ubuntu:24.04", {})).endswith("/__linux__/noble/latest")
    assert posit.repository(Distro("alpine:3.25", {})) == ""
