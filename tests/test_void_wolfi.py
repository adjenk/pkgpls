"""Void and Wolfi, whose indexes do not say which package has a program under its plain name."""

from __future__ import annotations

import pytest

from pkgpls.distro import find_distro
from pkgpls.survey import provider


@pytest.mark.parametrize(
    ("release", "name", "package"),
    [
        ("void", "bin:pkg-config", "pkgconf"),
        ("void", "bin:clang", "clang"),
        ("void", "bin:rustc", "rust"),
        ("void", "bin:gfortran", "gcc-fortran"),
        ("void", "bin:pg_config", "postgresql-libs-devel"),
        ("void", "bin:Magick++-config", "libmagick-devel"),
        ("void", "augeas.pc", "augeas-devel"),
        # Only the packages' lists of files have these
        ("void", "libcrypto.pc", "openssl-devel"),
        ("void", "jansson.h", "jansson-devel"),
        ("void", "libssh2.pc", "libssh2-devel"),
        ("void", "bin:apr-1-config", "apr-devel"),
        # No -devel package
        ("void", "nlohmann/json.hpp", "json-c++"),
        ("void", "pybind11/pybind11.h", "python3-pybind11"),
        ("void", "X11/X.h", "xorgproto"),
        # The headers, but no module
        ("void", "lmdb.h", "lmdb-devel"),
        # Programs: declared by the index, or only in the list of files
        ("void", "bin:doxygen", "doxygen"),
        ("void", "bin:unzip", "unzip"),
        ("void", "bin:ld", "binutils"),
        # The distro's default version, not the newest
        ("void", "bin:clang", "clang"),
        ("void", "dns_sd.h", "avahi-compat-libs-devel"),
        ("void", "libmagic.pc", "file-devel"),
        ("wolfi", "bin:pkg-config", "pkgconf"),
        ("wolfi", "bin:clang", "clang"),
        ("wolfi", "bin:go", "go"),
        ("wolfi", "bin:protoc", "protoc"),
        ("wolfi", "sybfront.h", "freetds-dev"),
        ("wolfi", "-ludunits2", "udunits-dev"),
    ],
)
def test_names_checked_in_the_distros_repository(release: str, name: str, package: str) -> None:
    assert provider(name, find_distro(release)) == package
