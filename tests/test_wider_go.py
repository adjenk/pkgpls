"""What a wider run of tests/e2e/go-source.sh, sorted by tools/triage.py, found missing."""

from __future__ import annotations

import pytest

from pkgpls.distro import find_distro
from pkgpls.survey import names_in, provider


@pytest.mark.parametrize(
    ("header", "release", "package"),
    [
        ("rados/librados.h", "fedora:45", "librados-devel"),
        ("rados/librados.h", "debian:13", "librados-dev"),
        ("rados/librados.h", "opensuse:16.0", "librados-devel"),
        ("rbd/librbd.h", "fedora:45", "librbd-devel"),
        ("cephfs/libcephfs.h", "debian:13", "libcephfs-dev"),
    ],
)
def test_ceph_client_headers(header: str, release: str, package: str) -> None:
    # go-ceph: "rados/command.go:5:11: fatal error: rados/librados.h: No such file or directory"
    log = f"command.go:5:11: fatal error: {header}: No such file or directory"
    assert names_in(log) == [header]
    assert provider(header, find_distro(release)) == package
