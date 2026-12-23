"""Debian's development packages that the maps do not have, under their names elsewhere."""

import pytest

from build_names import item, same
from pkgpls.distro import find_distro
from pkgpls.survey import provider


def found(name, items, files):
    """What `same` answers for one package, with files as package -> its items."""
    owners, base = {}, {}
    for package, has in files.items():
        for one in has:
            owners.setdefault(one, set()).add(package)
            base.setdefault(one.rpartition("/")[2], set()).add(package)
    return same({name: set(items)}, owners, base).get(name)


@pytest.mark.parametrize(
    ("path", "name"),
    [
        ("usr/include/pari/pari.h", "pari/pari.h"),
        ("usr/include/x86_64-linux-gnu/cblas_f77.h", "cblas_f77.h"),
        ("usr/lib/x86_64-linux-gnu/blas/libblas.so", "libblas.so"),
        ("usr/lib64/libblas.so", "libblas.so"),
        ("usr/lib64/libblas.so.3", None),
        ("usr/include/pari/readme", None),
    ],
)
def test_headers_go_by_their_path_and_libraries_by_their_name(path, name):
    assert item(path) == name


def test_the_same_name_needs_one_file_in_common():
    assert found("libpari-dev", ["pari/a.h"], {"pari-devel": ["pari/a.h"]}) == "pari-devel"
    assert found("libpari-dev", ["pari/a.h"], {"pari-devel": ["pari/b.h"]}) is None


def test_another_name_needs_most_of_the_files_and_the_library():
    klib = {"klib-devel": ["khash.h", "kseq.h", "ksort.h"]}
    assert found("libminimap2-dev", ["khash.h", "kseq.h", "libminimap2.so"], klib) is None
    sensors = {"lm_sensors-devel": ["sensors/sensors.h", "libsensors.so"]}
    items = ["sensors/sensors.h", "libsensors.so"]
    assert found("libsensors-dev", items, sensors) == "lm_sensors-devel"


def test_another_version_is_another_library():
    assert found("libdb5.3-dev", ["db.h"], {"libdb-4_8-devel": ["db.h"]}) is None
    assert found("libblosc2-dev", ["blosc2.h"], {"blosc-devel": ["blosc.h"]}) is None


def test_a_package_to_run_programs_is_not_the_development_one():
    assert found("llvm-dev", ["libLLVM.so"], {"llvm-libs": ["libLLVM.so"]}) is None


@pytest.mark.parametrize(
    ("package", "release", "name"),
    [
        ("libpari-dev", "opensuse:16.0", "pari-devel"),  # said not to exist, seen with fpylll
        ("libpari-dev", "fedora:45", "pari-devel"),
        ("libpari-dev", "ubuntu:24.04", "libpari-dev"),
        ("libblas-dev", "opensuse:16.0", "blas-devel"),
        ("liblapack-dev", "fedora:45", "lapack-devel"),
        ("libjbig-dev", "fedora:45", "jbigkit-devel"),
        ("libpari-dev", "alpine:3.25", None),  # no list of files there: nothing is claimed
    ],
)
def test_the_name_in_each_release(package, release, name):
    assert provider(f"package:{package}", find_distro(release)) == name
