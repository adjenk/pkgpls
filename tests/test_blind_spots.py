"""tools/blind_spots.py without the network, and the count it keeps from going down."""

import json

import blind_spots
from pkgpls.distro import find_distro


def test_no_message_that_was_answered_is_lost():
    distro = find_distro("debian:13")
    messages = json.loads(blind_spots.MESSAGES.read_text())
    verdicts = [blind_spots.verdict(message, distro) for message in messages]
    assert verdicts.count("right") >= 122
    assert verdicts.count("wrong") == 0


def test_options_are_words_of_the_text_that_the_maps_have():
    text = "Error: jq xyzzyq failed: cannot use libzbar.so.0 with XML/Parser.pm"
    found = blind_spots.options(text, find_distro("debian:13"))
    assert found["jq"] == ("bin:jq", "jq")
    assert found["libzbar.so.0"] == ("libzbar.so.0", "libzbar0t64")
    assert found["perl:XML::Parser"][1] == "libxml-parser-perl"
    assert "xyzzyq" not in found


def test_mining_asks_only_about_logs_pkgpls_does_not_read(tmp_path, monkeypatch, capsys):
    (tmp_path / "read.log").write_text("fatal error: zlib.h: No such file or directory")
    (tmp_path / "unread.log").write_text("the build wants gperf, and gives up")
    asked = []

    def answer(body, key, url):
        asked.append(body)
        criteria = body["questions"]["cause"]["criteria"]
        choice = next(key for key, text in criteria.items() if text.startswith("gperf "))
        return {"choice": choice, "confidence": 0.8}

    monkeypatch.setattr(blind_spots, "question", answer)
    blind_spots.mine(tmp_path, find_distro("debian:13"), "", "model", "http://localhost")
    out = capsys.readouterr().out
    assert len(asked) == 1
    assert "gperf -> bin:gperf, gperf (0.80); check it" in out
    assert "1 of 2 logs" in out
