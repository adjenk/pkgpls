import gzip
import io
import json
import tarfile

import pytest

from pkgpls.older import allows, older

CRAN = "https://cloud.r-project.org/src/contrib"


def source(name, description):
    made = io.BytesIO()
    with tarfile.open(fileobj=made, mode="w:gz") as files:
        member = tarfile.TarInfo(f"{name}/DESCRIPTION")
        member.size = len(description)
        files.addfile(member, io.BytesIO(description.encode()))
    return made.getvalue()


def cran(newest, **releases):
    """An index with this record of fw, and the releases that are in the archive."""
    pages = {f"{CRAN}/PACKAGES.gz": gzip.compress(f"Package: a\n\n{newest}\n\n".encode())}
    names = [version.replace("v", "").replace("_", ".") for version in releases]
    pages[f"{CRAN}/Archive/fw/"] = "".join(
        f'<a href="fw_{name}.tar.gz">' for name in names
    ).encode()
    for name, description in zip(names, releases.values(), strict=True):
        pages[f"{CRAN}/Archive/fw/fw_{name}.tar.gz"] = source("fw", description)
    return pages.__getitem__


def test_the_last_release_that_takes_this_r_is_found():
    get = cran(
        "Package: fw\nVersion: 2.1\nDepends: R (>= 4.6), methods",
        v1_9="Package: fw\nDepends: R (>= 3.5)\nImports: Rcpp (>= 1.0),\n  R6\n",
        v2_0="Package: fw\nDepends: R (>= 4.6.0)\n",
        v1_10="Package: fw\nDepends: methods, R (>= 4.1)\nImports: Rcpp (>= 1.0),\n  R6\n",
    )
    found = older("cran", "fw", "4.5.0", get)
    assert (found.version, found.why) == ("1.10", "2.1 wants R >= 4.6")
    assert found.address.endswith("/Archive/fw/fw_1.10.tar.gz")
    assert found.brings == ["methods", "Rcpp", "R6"]


def test_what_does_not_build_is_tried_in_the_series_before():
    get = cran("Package: fw\nVersion: 2.1.4", v2_1_3="Package: fw\n", v2_0_9="Package: fw\n")
    found = older("cran", "fw", "4.5.0", get)
    assert (found.version, found.why) == ("2.0.9", "2.1.4 does not build here")


def gems(*releases):
    said = [
        {"number": number, "platform": platform, "prerelease": False, "ruby_version": ruby}
        for number, platform, ruby in releases
    ]
    return lambda address: json.dumps(said).encode()


def test_a_gem_for_a_newer_ruby_is_taken_from_before():
    get = gems(
        ("3.0", "ruby", ">= 3.4"),
        ("2.10", "x86_64-linux", ">= 3.1"),
        ("2.9", "ruby", ">= 3.1"),
        ("2.10", "ruby", ">= 3.2, < 4.1.dev"),
    )
    found = older("gem", "fw", "3.3.8", get)
    assert (found.version, found.why) == ("2.10", "3.0 wants Ruby >= 3.4")
    assert older("gem", "fw", "3.4.1", get).version == "2.10"
    assert older("gem", "fw", "3.4.1", gems(("1.0", "ruby", ""))) is None


def test_no_answer_is_none():
    def get(address):
        raise OSError("no network")

    assert older("cran", "fw", "4.5.0", get) is None
    assert older("cpan", "Fw", "5.40", get) is None


@pytest.mark.parametrize(
    ("asked", "here", "fits"),
    [
        (">= 4.5", "4.5.0", True),
        (">= 4.5.1", "4.5", False),
        (">= 3.1, < 4.0", "4.0.0", False),
        ("", "1", True),
    ],
)
def test_what_a_version_allows(asked, here, fits):
    assert allows(asked, here) == fits
