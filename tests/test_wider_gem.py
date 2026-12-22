"""What a wider run of tests/e2e/gem-source.sh, sorted by tools/triage.py, found missing."""

from __future__ import annotations

import pytest

from pkgpls.distro import find_distro
from pkgpls.survey import names_in, provider


def packages(log: str, release: str) -> set[str | None]:
    distro = find_distro(release)
    return {provider(name, distro) for name in names_in(log)}


def test_ruby_gnome_gems_name_the_module() -> None:
    # cairo: ruby-pkg-config's check, then "cairo >= 1.2.0 doesn't exist."
    log = "checking for cairo version (>= 1.2.0)... no (nonexistent)\n*** extconf.rb failed ***"
    assert names_in(log) == ["cairo.pc"]
    assert packages(log, "fedora:45") == {"cairo-devel"}


def test_mkmf_without_the_pkg_config_program() -> None:
    # ruby-augeas on Debian 13: still "not found" once libaugeas-dev is there, for want of
    # pkg-config itself
    log = "checking for pkg-config for augeas... not found\n*** extconf.rb failed ***"
    assert packages(log, "debian:13") == {"libaugeas-dev", "pkgconf"}


@pytest.mark.parametrize(
    ("release", "package"),
    [("fedora:45", "gdbm-devel"), ("debian:13", "libgdbm-dev"), ("alpine:3.25", "gdbm-dev")],
)
def test_a_library_with_no_module_gets_its_headers_package(release: str, package: str) -> None:
    # gdbm: "checking for gdbm_open() in -lgdbm... no"
    log = "checking for gdbm_open() in -lgdbm... no\n*** extconf.rb failed ***"
    assert packages(log, release) == {package}


def test_freetds_sybfront() -> None:
    # tiny_tds
    assert provider("sybfront.h", find_distro("fedora:45")) == "freetds-devel"
    assert provider("sybfront.h", find_distro("debian:13")) == "freetds-dev"
