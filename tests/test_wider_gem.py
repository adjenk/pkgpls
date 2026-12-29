"""What a wider run of tests/e2e/gem-source.sh, sorted by tools/triage.py, found missing."""

from __future__ import annotations

import pytest

from pkgpls.distro import find_distro
from pkgpls.survey import names_in, one_of_each, provider


def packages(log: str, release: str) -> set[str | None]:
    """What the CLI installs: one of each set of alternatives, as pkgpls find does."""
    distro = find_distro(release)
    return {provider(name, distro) for name in one_of_each(names_in(log), distro)}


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


def test_readline_or_libedit_not_both() -> None:
    # readline-ext: it takes either, and any one terminal library
    log = (
        "checking for tgetnum() in -lncurses... no\nchecking for tgetnum() in -ltermcap... no\n"
        "checking for tgetnum() in -lcurses... no\nchecking for readline/readline.h... no\n"
        "checking for editline/readline.h... no\n*** extconf.rb failed ***"
    )
    assert packages(log, "fedora:45") == {"ncurses-devel", "readline-devel"}
    assert packages(log, "debian:13") == {"libncurses-dev", "libreadline-dev"}


def test_solaris_socket_libraries_are_not_missing() -> None:
    # openssl and every mkmf extension: "checking for t_open() in -lnsl... no"
    log = (
        "checking for t_open() in -lnsl... no\nchecking for socket() in -lsocket... no\n"
        "checking for openssl/ssl.h... no\n*** extconf.rb failed ***"
    )
    assert packages(log, "fedora:45") == {"openssl-devel"}


@pytest.mark.parametrize("release", ["alpine:3.25", "debian:13", "fedora:45"])
def test_rugged_writes_cmake_with_capitals(release: str) -> None:
    log = (
        "checking for gmake... yes\nchecking for cmake... no\n"
        "ERROR: CMake is required to build Rugged.\n*** extconf.rb failed ***"
    )
    assert packages(log, release) == {"cmake"}


def test_rugged_does_not_need_the_gssapi_libgit2_looks_for() -> None:
    log = (
        "-- Checking for module 'heimdal-gssapi'\n--   Package 'heimdal-gssapi' not found\n"
        "-- Could NOT find GSSAPI (missing: GSSAPI_LIBRARIES GSSAPI_INCLUDE_DIR) \n"
        "-- Could NOT find OpenSSL, try to set the path (missing: OPENSSL_CRYPTO_LIBRARY)\n"
        "CMake Error at cmake/SelectHTTPSBackend.cmake:34 (message):\n"
        "  Unable to autodetect a usable HTTPS backend.\n"
    )
    assert packages(log, "alpine:3.25") == {"openssl-dev"}


def test_gssapi_stays_when_the_error_is_about_it() -> None:
    log = (
        "-- Could NOT find GSSAPI (missing: GSSAPI_LIBRARIES)\n"
        "CMake Error at CMakeLists.txt:9 (message):\n  GSSAPI is required\n"
    )
    assert "cmake:GSSAPI" in names_in(log)


@pytest.mark.parametrize("release", ["debian:13", "fedora:45", "opensuse:16.0", "alpine:3.25"])
def test_setuptools_rust_asks_for_a_compiler_in_words(release: str) -> None:
    log = "running build_rust\nerror: can't find Rust compiler\n\nIf you are using an outdated pip"
    assert names_in(log) == ["bin:cargo"]
    assert "cargo" in str(packages(log, release)) or "rust" in str(packages(log, release))


def test_the_gem_pkg_config_names_a_module_with_no_version() -> None:
    log = "have_package: checking for yaz... -------------------- no (nonexistent)\n"
    assert packages(log, "debian:13") == {"libyaz-dev"}
