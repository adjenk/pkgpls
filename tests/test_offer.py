import pytest

from pkgpls import before, offer
from pkgpls.distro import find_distro

DEBIAN = find_distro("debian:13")


@pytest.mark.parametrize(
    ("command", "names"),
    [
        ("cpan -T Text::Hunspell Punk::OAuth2", ["cpan:Text::Hunspell", "cpan:Punk::OAuth2"]),
        (
            'apt-get update; Rscript -e "install.packages(c(\\"xslt\\",\\"bigcurve\\"),'
            ' repos=\\"https://cloud.r-project.org\\")" && cpanm -n Punk && gem install http3',
            ["cran:xslt", "cran:bigcurve", "cpan:Punk", "gem:http3"],
        ),
        ("Rscript -e 'install.packages(\"poisbinom\")' 2>&1 | tail -4", ["cran:poisbinom"]),
        ("sudo -E timeout 900 cpanm -j 4 Moose >log 2>&1", ["cpan:Moose"]),
        # Another place, another version, or nothing to build
        ('Rscript -e \'install.packages("poisbinom", lib="/tmp/l")\'', []),
        ("Rscript -e 'install.packages(\"./a_1.0.tar.gz\", repos=NULL)'", []),
        ("grep -n 'install.packages(\"x\")' setup.R", []),
        ("cpanm -L local Moose", []),
        ("cpanm --installdeps .", []),
        ("cpanm ./Punk-0.1.tar.gz", []),
        ("gem install pg -v 1.2.3", []),
        ("gem list pg; cpanm --version; echo cpanm Moose", []),
        ("docker run x cpanm Moose", []),
        ("pkgpls run --install -- cpanm Moose", []),
    ],
)
def test_the_projects_that_a_command_builds_are_read(command, names):
    assert offer.wanted(command) == names


@pytest.fixture
def here(monkeypatch):
    monkeypatch.setattr(offer, "at_work", lambda: None)
    monkeypatch.setattr(offer.shutil, "which", lambda name: f"/usr/bin/{name}")


def test_get_is_offered_once_in_a_session(here, tmp_path):
    def ask(command, session="s"):
        payload = {"session_id": session, "tool_input": {"command": command}}
        said = before.answer(payload, "debian:13", run=lambda argv: "", folder=tmp_path / "seen")
        return said["hookSpecificOutput"]["permissionDecisionReason"] if said else ""

    assert "`pkgpls get cpan:Punk::OAuth2`" in ask("cpanm Punk::OAuth2")
    assert ask("cpanm Punk::OAuth2") == ask("cpanm Moose") == ""
    assert "pkgpls get" in ask("cpanm Moose", session="another")


def test_get_is_not_offered_where_it_does_not_help_or_cannot_run(here, monkeypatch):
    assert offer.instead("gem install rake", DEBIAN) == ""  # only Ruby
    assert "gem:pg" in offer.instead("gem install pg", DEBIAN)
    monkeypatch.setattr(offer, "at_work", lambda: (7, 1.0))
    assert offer.instead("cpanm Moose", DEBIAN) == ""
    monkeypatch.setattr(offer, "at_work", lambda: None)
    monkeypatch.setattr(offer.shutil, "which", lambda name: None)
    assert offer.instead("cpanm Moose", DEBIAN) == ""
