import pytest

from pkgpls.distro import find_distro
from pkgpls.words import MOST, packages_named

FFT = "Could not find a supported FFT library (MKL, cuFFT or FFTW)"
FITS = (
    "RuntimeError: native xstar-tools wheel build requires CFITSIO development metadata"
    " (pkg-config cfitsio); install the platform CFITSIO development package or set XSTAR_TOOLS_X"
)


@pytest.mark.parametrize(
    ("release", "fftw", "cfitsio"),
    [
        ("debian:13", "libfftw3-dev", "libcfitsio-dev"),
        ("opensuse:16.0", "fftw3-devel", "cfitsio-devel"),
        ("arch", "fftw", "cfitsio"),
    ],
)
def test_a_library_that_a_project_names_in_its_own_words(release, fftw, cfitsio):
    distro = find_distro(release)
    assert packages_named([FFT], distro) == [fftw]
    assert packages_named([FITS], distro) == [cfitsio]


@pytest.mark.parametrize(
    "line",
    [
        "-- Found FFTW: /usr/lib/libfftw3.so",  # it is there
        "writing requirements to gdal-utils/GDAL.egg-info/requires.txt",
        "bindings.h:228:35:   required from 'std::vector<QPDF*> reachable_from()'",
        '  File "/tmp/fftw.py", line 3, in <module> # requires FFTW',
        "set(FFTW_ROOT) is required",
        "a string is required, and the version was not found",
        "could not find /opt/fftw/include",
    ],
)
def test_a_name_that_is_there_for_another_reason(line):
    assert packages_named([line], find_distro("debian:13")) == []


def test_only_some_are_tried():
    line = "please install FFTW, CFITSIO, HDF5, cairo and zlib"
    assert len(packages_named([line], find_distro("debian:13"))) == MOST
