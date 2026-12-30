import io
import os
import tarfile
import time

import pytest

from pkgpls import kept
from pkgpls.distro import find_distro

DEBIAN = find_distro("debian:13")


@pytest.fixture
def gems(tmp_path, monkeypatch):
    """A Ruby whose gems are in this folder."""
    folder = tmp_path / "gems"
    folder.mkdir()
    monkeypatch.setattr(kept, "language", lambda kind: ("3.3.0", [str(folder)]))
    (folder / "old.rb").write_text("was here")
    return folder


@pytest.fixture
def place(tmp_path):
    return kept.folder(str(tmp_path / "cache"))


def made(gems, place, monkeypatch, names=("pg", "ox")):
    since = os.lstat(gems / "old.rb").st_ctime + 0.001
    time.sleep(0.02)
    (gems / "pg").mkdir()
    (gems / "pg/pg.so").write_text("compiled")
    monkeypatch.setattr(kept, "_linked", lambda path, distro: ["libpq5"][: path.suffix == ".so"])
    return kept.keep(place, DEBIAN, "gem", names, since, ["g++", "libpq-dev", "ruby-rack", "make"])


def test_what_was_compiled_comes_back_with_what_it_is_linked_to(gems, place, monkeypatch):
    bundle = made(gems, place, monkeypatch)
    assert bundle.packages == ["libpq5", "ruby-rack"]  # and nothing that only a compilation wants
    (gems / "pg/pg.so").unlink()
    (gems / "old.rb").write_text("newer")
    assert kept.find(place, DEBIAN, "gem", ["pg", "nokogiri"]) is None
    assert kept.find(place, find_distro("debian:12"), "gem", ["pg"]) is None
    assert kept.find(place, DEBIAN, "cpan", ["pg"]) is None
    found = kept.find(place, DEBIAN, "gem", ["pg"])
    assert kept.unpack(found)
    assert (gems / "pg/pg.so").read_text() == "compiled"
    assert (gems / "old.rb").read_text() == "newer"  # it was there before, so it is not kept


def test_what_get_installed_for_another_language_is_not_asked_for(gems, place, monkeypatch):
    monkeypatch.setattr(kept, "_linked", lambda path, distro: set())
    names = ["r-base-core", "libdbi-perl", "perl-modules-5.40", "ruby-rack", "libxml2"]
    bundle = kept.keep(place, DEBIAN, "gem", ["pg"], 0, names)
    assert bundle.packages == ["libxml2", "ruby-rack"]


def test_a_bundle_of_another_ruby_or_of_long_ago_is_not_used(gems, place, monkeypatch):
    made(gems, place, monkeypatch)
    found = kept.find(place, DEBIAN, "gem", ["pg"])
    monkeypatch.setattr(kept, "language", lambda kind: ("3.4.0", [str(gems)]))
    assert not kept.unpack(found)
    monkeypatch.setattr(kept.time, "time", lambda: found.made + kept.MAX_AGE + 1)
    assert kept.find(place, DEBIAN, "gem", ["pg"]) is None


def test_nothing_is_written_out_of_the_folders_of_the_language(gems, place, monkeypatch, tmp_path):
    made(gems, place, monkeypatch)
    found = kept.find(place, DEBIAN, "gem", ["pg"])
    for name in (f"{tmp_path}/other", f"{gems}/../other"):
        with tarfile.open(found.file, "w:gz") as files:
            member = tarfile.TarInfo(name.lstrip("/"))
            member.size = 1
            files.addfile(member, io.BytesIO(b"x"))
        assert not kept.unpack(found)
    assert not (tmp_path / "other").exists()


def test_a_folder_that_others_can_write_to_is_not_used(tmp_path):
    shared = tmp_path / "shared"
    shared.mkdir()
    shared.chmod(0o777)
    assert kept.folder(str(shared)) is None
    shared.chmod(0o755)
    assert kept.folder(str(shared)) == shared
    assert kept.folder("") is None
