"""Development packages that do not declare their module, and headers with no answer anywhere."""

from __future__ import annotations

import pytest

from pkgpls.distro import find_distro
from pkgpls.survey import provider


@pytest.mark.parametrize(
    ("release", "name", "package"),
    [
        ("rhel:9", "lame/lame.h", "lame-devel@CRB"),
        ("rhel:9", "suitesparse/umfpack.h", "suitesparse-devel@CRB"),
        ("rhel:9", "zmq.hpp", "cppzmq-devel@EPEL"),
        ("rhel:10", "-lmp3lame", "lame-devel@CRB"),
        ("amazonlinux:2023", "lame/lame.h", "lame-devel@SPAL"),
        ("amazonlinux:2023", "pybind11/pybind11.h", "pybind11-devel"),
        ("amazonlinux:2023", "fcgiapp.h", "fcgi-devel"),
        ("debian:13", "umfpack.h", "libsuitesparse-dev"),
        ("fedora:45", "cholmod.h", "suitesparse-devel"),
        ("fedora:45", "CL/cl.h", "opencl-headers"),
        ("debian:13", "CL/cl2.hpp", "opencl-clhpp-headers"),
        ("debian:13", "libqhull_r/qhull_ra.h", "libqhull-dev"),
        ("fedora:45", "libqhull_r/qhull_ra.h", "qhull-devel"),
    ],
)
def test_the_package_with_the_header(release: str, name: str, package: str) -> None:
    assert provider(name, find_distro(release)) == package
