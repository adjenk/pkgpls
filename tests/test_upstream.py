import gzip
import io
import json
import tarfile

from pkgpls import upstream
from pkgpls.distro import find_distro

DEBIAN = find_distro("debian:13")


def packed(files, mode="w:gz"):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode=mode) as archive:
        for name, text in files.items():
            info = tarfile.TarInfo(name)
            body = text if isinstance(text, bytes) else text.encode()
            info.size = len(body)
            archive.addfile(info, io.BytesIO(body))
    return data.getvalue()


CRAN = """Package: fw
Version: 1.0
Depends: R (>= 3), Rcpp (>= 1.0)
NeedsCompilation: yes

Package: Rcpp
Version: 2
Imports: methods, deep
NeedsCompilation: yes

Package: deep
Version: 3
NeedsCompilation: no
"""
PAGES = {
    "https://cloud.r-project.org/src/contrib/PACKAGES.gz": gzip.compress(CRAN.encode()),
    "https://cloud.r-project.org/src/contrib/fw_1.0.tar.gz": packed(
        {"fw/src/a.c": "#include <fftw3.h>\n", "fw/src/Makevars": "PKG_LIBS = -lfftw3\n"}
    ),
    "https://rubygems.org/api/v1/gems/md.json": json.dumps(
        {
            "dependencies": {"runtime": [{"name": "ffi"}]},
            "gem_uri": "https://rubygems.org/gems/md-1.gem",
        }
    ).encode(),
    "https://rubygems.org/gems/md-1.gem": packed(
        {
            "data.tar.gz": packed(
                {
                    "ext/md/extconf.rb": "abort unless have_library 'yaml'\n",
                    "ext/md/a.c": "#include <yaml.h>\n",
                }
            )
        },
        "w",
    ),
    "https://fastapi.metacpan.org/v1/download_url/A::B": json.dumps(
        {"distribution": "A-B", "download_url": "https://cpan.metacpan.org/authors/A-B-1.tar.gz"}
    ).encode(),
    "https://fastapi.metacpan.org/v1/release/A-B": json.dumps(
        {
            "dependency": [
                {"module": "DBI", "phase": "runtime", "relationship": "requires"},
                {"module": "perl", "phase": "runtime", "relationship": "requires"},
                {"module": "Test::X", "phase": "test", "relationship": "requires"},
            ]
        }
    ).encode(),
    "https://cpan.metacpan.org/authors/A-B-1.tar.gz": packed(
        {"A-B-1/Makefile.PL": "LIBS => ['-lexpat']", "A-B-1/B.xs": "#include <expat.h>\n"}
    ),
    "https://pypi.org/pypi/pure/json": json.dumps(
        {"urls": [{"filename": "pure-1-py3-none-any.whl", "packagetype": "bdist_wheel"}]}
    ).encode(),
}


def get(url):
    if url not in PAGES:
        raise OSError(url)
    return PAGES[url]


def test_each_index_says_what_a_project_wants():
    ones = [("cran", "fw"), ("gem", "md"), ("cpan", "A::B"), ("pypi", "pure"), ("gem", "nothere")]
    read = upstream.read_all(ones, get)
    assert read["cran", "fw"].brings == [("cran", "Rcpp"), ("cran", "deep")]
    assert read["gem", "md"].brings == [("gem", "ffi")]
    assert read["cpan", "A::B"].brings == [("cpan", "DBI")]
    assert read["pypi", "pure"].ready and read["gem", "nothere"] == upstream.Source()
    wants = {one: upstream.packages_for(*one, read[one], DEBIAN) for one in ones}
    assert wants["cran", "fw"] == {"libfftw3-dev"}
    assert wants["gem", "md"] == {"libyaml-dev"}
    assert wants["cpan", "A::B"] == {"libexpat1-dev"}
    assert not wants["pypi", "pure"] and not wants["gem", "nothere"]


def test_an_address_of_another_place_is_not_read():
    bad = json.dumps({"dependencies": {"runtime": []}, "gem_uri": "https://evil.example/x"})
    pages = {"https://rubygems.org/api/v1/gems/x.json": bad.encode()}
    assert upstream.read_all([("gem", "x")], pages.__getitem__)["gem", "x"].asks == []
