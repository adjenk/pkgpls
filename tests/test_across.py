"""The same errors on every release: a fix for one distro must not change what another one gets."""

import json

import pytest

import across
from pkgpls.distro import find_distro, supported
from pkgpls.survey import provider


def test_no_release_answers_something_else_than_before():
    changed = across.changes(across.kept()[1], across.answers())
    how = "read each one, and if it is right: PYTHONPATH=src python3 tools/across.py --accept"
    assert not changed, "\n".join([*changed, how])


def test_each_error_has_a_stage_and_each_release_an_answer():
    stages, answers = across.kept()
    messages = {one["tool"]: one for one in json.loads(across.MESSAGES.read_text())}
    assert set(stages) == set(answers) == set(messages)
    assert set(stages.values()) == set(across.STAGES)
    assert all(list(one) == supported() for one in answers.values())


def test_what_no_package_solves_has_no_answer_anywhere():
    stages, answers = across.kept()
    found = {tool: set(answers[tool].values()) for tool in stages if stages[tool] == "none"}
    assert found and all(packages == {""} for packages in found.values())


def test_a_change_on_one_release_is_told():
    before = {"jq": {"arch": "jq", "void": "jq"}, "gone": {"arch": "gone"}}
    now = {"jq": {"arch": "jq", "void": ""}, "new": {"arch": "new"}}
    assert across.changes(before, now) == [
        "jq on void: jq -> nothing",
        "gone on arch: gone -> nothing",
        "new on arch: nothing -> new",
    ]


@pytest.mark.parametrize(
    "release, package",
    [
        ("fedora:45", "java-25-openjdk-headless"),
        ("rhel:8", "java-21-openjdk-headless"),
        ("opensuse:15.6", "java-21-openjdk-headless"),
        ("tumbleweed", "java-25-openjdk-headless"),
    ],
)
def test_java_on_the_systems_that_choose_it_among_alternatives(release, package):
    distro = find_distro(release)
    assert provider("bin:java", distro) == package
    assert package in {name for value in distro.packages.values() for name in value.split()}


def test_jev_is_only_compared(monkeypatch, capsys):
    monkeypatch.setattr(
        across, "question", lambda body, key: {"choice": "header", "confidence": 0.9}
    )
    kept = across.ANSWERS.read_text()
    monkeypatch.setattr(across, "api_key", lambda: "ts-1")
    assert across.main(["--stages"]) == 0
    out = capsys.readouterr().out
    assert "jq: program here, Jev says header (0.90)" in out and "of 151" in out
    assert across.ANSWERS.read_text() == kept
