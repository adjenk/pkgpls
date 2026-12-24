"""The headers and libraries that no pkg-config module tells of, from tools/build_files.py."""

import pytest

from build_files import files_of, missing, name_of_file, owners_of
from pkgpls.distro import Distro, find_distro
from pkgpls.survey import provider


@pytest.mark.parametrize(
    ("path", "name"),
    [
        ("usr/include/giac/giac.h", "giac/giac.h"),
        ("usr/include/x86_64-linux-gnu/pari/pari.h", "pari/pari.h"),
        ("usr/lib64/libgiac.so", "-lgiac"),
        ("usr/lib/x86_64-linux-gnu/libgiac.so", "-lgiac"),
        ("usr/lib64/libgiac.so.0", ""),
        ("usr/lib64/compiz/libpng.so", ""),  # a plugin, that no linker finds
        ("usr/share/doc/giac/giac.h", ""),
    ],
)
def test_what_a_file_is_called_by_who_looks_for_it(path, name):
    assert name_of_file(path) == name


def found(*files, known=()):
    return missing(owners_of(files), Distro("fedora:45", dict(known), {}))


def test_a_header_is_known_by_the_directory_of_its_library():
    files = found(("usr/include/giac/giac.h", "giac-devel"))
    assert files == {"dev:giac/": "giac-devel", "dev:giac.h": "giac-devel"}
    known = Distro("fedora:45", {"dev:giac/": "giac-devel"}, {})
    assert provider("giac/config.h", known) == "giac-devel"


def test_what_the_other_maps_answer_is_left_out():
    assert not found(("usr/lib64/libz.so", "zlib-devel"), known={"pc:zlib": "zlib-devel"}.items())


def test_the_library_of_the_linker_comes_before_a_plugin_of_its_name():
    known = {"libpng.so": "compiz-plugins"}
    files = found(
        ("usr/lib64/libpng.so", "libpng12-compat-devel"),
        ("usr/lib64/libpng.so", "libpng16-compat-devel"),
        known=known.items(),
    )
    assert files == {"dev:-lpng": "libpng16-compat-devel"}
    assert provider("-lpng", Distro("fedora:45", known | files, {})) == "libpng16-compat-devel"


def test_a_name_that_two_packages_have_is_left_out():
    assert not found(("usr/lib64/libx.so", "one-devel"), ("usr/lib64/libx.so", "two-devel"))


def test_a_header_that_can_be_of_the_project_itself_is_left_out():
    assert not found(("usr/include/utils.h", "thing-devel"))
    assert "dev:first.h" not in found(("usr/include/giac/first.h", "giac-devel"))


def test_a_library_with_a_version_in_its_directory_is_found_without_it():
    files = found(("usr/include/openjpeg-2.5/openjpeg.h", "openjpeg2-devel"))
    assert files["dev:openjpeg.h"] == "openjpeg2-devel"


def test_a_package_of_another_repository_is_for_when_the_own_ones_lack_it():
    mine, extra = ("usr/lib64/libx.so", "x-devel"), ("usr/lib64/libx.so", "x-other-devel@EPEL")
    assert found(mine, extra) == {"dev:-lx": "x-devel"}
    assert found(extra) == {"dev:-lx": "x-other-devel@EPEL"}


def test_debians_list_of_files_is_read(monkeypatch):
    import gzip

    text = "usr/include/giac/giac.h      libdevel/libgiac-dev\nbin/x  admin/x\n"
    monkeypatch.setattr("build_files._download", lambda url: gzip.compress(text.encode()))
    distro = {"id": "debian:13", "format": "debian", "urls": ["https://x/Contents-amd64.gz"]}
    assert list(files_of(distro)) == [("usr/include/giac/giac.h", "libgiac-dev")]


@pytest.mark.parametrize(
    ("release", "name", "package"),
    [
        ("opensuse:16.0", "giac/giac.h", "giac-devel"),
        ("opensuse:16.0", "pari/pari.h", "pari-devel"),
        ("opensuse:16.0", "openjpeg.h", "openjpeg2-devel"),
        ("opensuse:16.0", "-lpng", "libpng16-compat-devel"),
        ("opensuse:16.0", "-lz", "zlib-devel"),
        ("debian:13", "windowsmediaphoto.h", "libjxr-dev"),
        ("debian:13", "-lzfp", "libzfp-dev"),
        ("debian:13", "-lssl", "libssl-dev"),
        ("fedora:45", "pari/pari.h", "pari-devel"),
    ],
)
def test_libraries_with_no_module_have_their_package(release, name, package):
    assert provider(name, find_distro(release, "x86_64")) == package


@pytest.mark.parametrize(
    "name", ["utils.h", "config.h", "common/log.h", "version.h", "myproject.h"]
)
def test_the_files_of_a_project_are_of_no_package(name):
    for release in ("opensuse:16.0", "debian:13", "fedora:45", "arch"):
        assert provider(name, find_distro(release, "x86_64")) is None


def test_npm_on_opensuse_is_not_the_wrapper_that_looks_for_it():
    assert provider("bin:npm", find_distro("opensuse:16.0", "x86_64")) == "npm-default"
    assert provider("bin:npm", find_distro("debian:13", "x86_64")) == "npm"
