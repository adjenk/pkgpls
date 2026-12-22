"""Amazon Linux 2023 and SPAL, Amazon's supplementary repository, which has to be enabled first."""

from __future__ import annotations

import pytest

from pkgpls.distro import find_distro
from pkgpls.survey import provider


@pytest.mark.parametrize(
    ("name", "package"),
    [
        ("portaudio.h", "portaudio-devel@SPAL"),
        ("hdf5.h", "hdf5-devel@SPAL"),
        ("libavcodec.pc", "libavcodec-free-devel@SPAL"),
        ("tesseract.pc", "tesseract-devel@SPAL"),
        ("vips.pc", "vips-devel@SPAL"),
        # In the main repository, which comes first
        ("zlib.h", "zlib-devel"),
        ("sybfront.h", "freetds-devel"),
        ("-ludunits2", "udunits2-devel"),
    ],
)
def test_the_repository_is_named(name: str, package: str) -> None:
    assert provider(name, find_distro("amazonlinux:2023")) == package
