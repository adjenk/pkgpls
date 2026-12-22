"""What a run of tests/e2e/pip-source.sh on Ubuntu 22.04 and 24.04 found missing."""

from __future__ import annotations

from pkgpls.distro import find_distro
from pkgpls.hook import might_be_missing
from pkgpls.survey import names_in, provider, wrong_versions


def test_meson_without_the_pkg_config_program() -> None:
    # shapely on Ubuntu 24.04. Older Mesons say "Pkg-config binary for machine".
    for what in ("Pkg-config", "Pkg-config binary"):
        log = (
            "../meson.build:98:13: ERROR: Dependency lookup for geos with method 'pkg-config'"
            f" failed: {what} for machine host machine not found. Giving up."
        )
        assert names_in(log) == ["bin:pkg-config", "geos.pc"]
    distro = find_distro("ubuntu:24.04")
    assert [provider(name, distro) for name in names_in(log)] == ["pkgconf", "libgeos-dev"]


def test_libraries_that_are_too_old() -> None:
    # pyproj on Ubuntu 22.04 and pygit2 on both: no package helps, so say what is wrong
    proj = (
        "ERROR: Minimum supported PROJ version is 9.2.0, installed version is 8.2.1. For more"
        " information see: https://pyproj4.github.io/pyproj/stable/installation.html"
    )
    git = "src/types.h:38:2: error: #error You need a compatible libgit2 version (1.9.x)"
    heif = (
        '_pillow_heif.c:6:6: error: #error "pillow_heif requires libheif >= 1.23.4"\n'
        "_pillow_heif.c:8:10: fatal error: libheif/heif_tiling.h: No such file or directory"
    )
    assert names_in(heif.partition("\n")[2]) == ["libheif/heif_tiling.h"]
    for log, expected in (
        (heif, ("libheif", ">= 1.23.4", "")),
        (proj, ("PROJ", ">= 9.2.0", "8.2.1")),
        (git, ("libgit2", "1.9.x", "")),
    ):
        assert names_in(log) == []
        assert [(w.name, w.needs, w.found) for w in wrong_versions(log)] == [expected]
        assert might_be_missing(log)


def test_gdals_bindings_and_an_older_gdal() -> None:
    log = (
        "Exception: Python bindings of GDAL 3.13.4 require at least libgdal 3.13.4, but 3.4.1 was"
        " found"
    )
    assert names_in(log) == []
    (wrong,) = wrong_versions(log)
    assert (wrong.name, wrong.needs, wrong.found) == ("libgdal", ">= 3.13.4", "3.4.1")
    assert might_be_missing(log)
