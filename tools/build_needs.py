"""Rebuild src/pkgpls/needs.txt.gz: what projects of PyPI, crates.io, CPAN... need to be built.

    PYTHONPATH=src python3 tools/build_needs.py

Debian builds thousands of projects of each language from source, and each recipe declares the
packages it needs. That is an answer before the first failure. The names are Debian's; for another
distribution pkgpls looks up the package that has the same files there.

A recipe also builds what is optional (Pillow with every image format), so the list can be longer
than a build strictly needs. What is only for tests or documentation is left out.
"""

from __future__ import annotations

import gzip
import io
import re
from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping

from build_index import _download, write
from pkgpls.distro import find_distro
from pkgpls.needs import NEEDS, RECIPES, normal
from pkgpls.survey import provider

BASE = "https://deb.debian.org/debian/dists/trixie/main"
MINIMUM = 1000
# Programs that a build runs and that the language's own tools do not bring
TOOLS = {"cmake", "swig", "gfortran", "pkgconf", "bison", "flex", "nasm", "yasm", "gperf"}
TOOLS |= {"protobuf-compiler", "autoconf", "automake", "libtool"}
# What the release on PyPI asks for and the recipe does not say, each seen in a build from source
_ALSO = {
    "pypi:pygobject": "libcairo2-dev libffi-dev libgirepository-2.0-dev",
    "pypi:dbus-python": "libdbus-1-dev libgio-2.0-dev",
    "pypi:pygraphviz": "graphviz libgraphviz-dev pkgconf",
    # It loads only beside an lxml compiled with the same libxml2, and lxml needs libxslt
    "pypi:html5-parser": "libxml2-dev libxslt1-dev pkgconf",
    # It downloads its own protobuf, and does not link with Debian's static one
    "pypi:onnx": "git",
    # It links with -lltdl, which only Debian's libxmlsec1-dev brings, and loads only beside an lxml
    # compiled with the same libxml2
    "pypi:xmlsec": (
        "libltdl-dev=ltdl.h libxml2-dev libxmlsec1-dev libxmlsec1-openssl=libxmlsec1-openssl.so.1"
        " libxslt1-dev"
    ),
}
# On PyPI these names are of other programs than the ones Debian packages: tf is of Terraform there
# and of robots here. Found by comparing home pages, then descriptions, by TypeSafe's Jev and by eye
_NAMESAKES = set(
    re.findall(
        r"\S+",
        "pypi:bcc pypi:bondpy pypi:camera-calibration pypi:cockpit pypi:crit pypi:genometools"
        " pypi:ipp pypi:louis pypi:mirage pypi:mrpt pypi:music pypi:ntp pypi:opendrop pypi:pcs"
        " pypi:plt pypi:pysvn pypi:rpm pypi:selinux pypi:setools pypi:shredder pypi:spexpy"
        " pypi:sword pypi:tf pypi:uncalled pypi:unicycler pypi:zenmap pypi:zookeeper",
    )
)
_DEVELOPMENT = re.compile(r"[a-z0-9][a-z0-9.+-]+-dev(?:-compat)?(?![\w-])")
_BOOST = re.compile(r"libboost-(?!numpy|python)[a-z-]+-dev")
MAX_BEHIND = 4  # one that stands for more is a whole desktop, not what a project needs
_SAME = {"pkg-config": "pkgconf"}
# The language itself, and Debian's packages of its libraries, which pip or cargo bring
_OWN = re.compile(
    r"(?:lib)?python3?(?:\..*|-.*)?|.*python3?-.*|librust-.*|golang-.*|libghc-.*|ruby-.*|node-.*"
    r"|r-.*|libnode-dev|perl-xs-dev|libperl-dev|ruby-dev|gir1\.2-.*|cython.*|pybind11-dev"
    r"|libboost-python.*|debhelper.*|dh-.*|dpkg-dev|libc6-dev|linux-libc-dev|libgcc-.*|libstdc.*"
    r"|autotools-dev|libpkgconf-dev"
)
_BINARIES = {
    "gem": re.compile(r"ruby-(.+)"),
    "npm": re.compile(r"node-(.+)"),
    "cran": re.compile(r"r-(?:cran|bioc)-(.+)"),
    "cpan": re.compile(r"lib(.+)-perl"),
    "hackage": re.compile(r"libghc-(.+)-dev"),
}
_METADATA = re.compile(
    r"usr/lib/python3(?:\.\d+)?/dist-packages/([\w.]+?)-[^/]*\.(?:egg|dist)-info(?:/.*)?"
)


def paragraphs(text: str) -> Iterator[dict[str, str]]:
    for block in text.split("\n\n"):
        fields = re.findall(r"^([\w-]+): ?(.*(?:\n[ \t].*)*)", block, re.MULTILINE)
        if fields:
            yield {name: value.replace("\n", " ") for name, value in fields}


def native(declared: str, behind: Mapping[str, list[str]], known: Mapping[str, str]) -> list[str]:
    """The development packages and build tools of a Depends field, without the language's own."""
    found = set()
    for one in declared.split(","):
        # The first of alternatives; nothing for tests, documentation or another system
        first = one.partition("|")[0].strip()
        match = re.match(r"[a-z0-9][a-z0-9.+-]+", first)
        if not match or re.search(r"<!no(?:check|doc)|<cross>|\[(?!.*(?:amd64|any))[^!]", first):
            continue
        if re.search(r"\[[^\]]*!(?:linux|amd64)", first):
            continue
        name = _SAME.get(match[0], match[0])
        if name in TOOLS:
            found.add(name)
        elif name in known and not _OWN.fullmatch(name):
            found.add(known[name])
        elif not _OWN.fullmatch(name):
            found.update(behind.get(name, ()))
    return sorted(found)


def behind_names(
    empty: Iterable[str], packages: Iterable[dict[str, str]], known: Mapping[str, str]
) -> dict[str, list[str]]:
    """Names that hold no files -> the packages behind them, as they are looked up: libhdf5-mpi-dev
    only depends on others, and libldap2-dev is a name that libldap-dev provides."""
    wanted = set(empty)
    there: dict[str, dict[str, str]] = {}
    provided: dict[str, str] = {}
    for package in packages:
        own = package.get("Package", "")
        there[own] = package
        for name in re.findall(r"[a-z0-9][a-z0-9.+-]+-dev(?![\w-])", package.get("Provides", "")):
            provided.setdefault(name, own)

    def follow(name: str, depth: int) -> list[str]:
        if name in known:
            return [known[name]]
        if depth == 0:
            return []
        if name not in there:
            return follow(provided[name], depth - 1) if name in provided else []
        first = [one.partition("|")[0].strip() for one in there[name].get("Depends", "").split(",")]
        needed = [match[0] for one in first if (match := _DEVELOPMENT.match(one))]
        return [found for one in needed for found in follow(one, depth - 1)]

    behind = {}
    for name in wanted:
        if _BOOST.fullmatch(name):  # one package on Debian for each part, elsewhere one for all
            behind[name] = [f"{name}=boost/version.hpp"]
        elif 0 < len(found := follow(name, 3)) <= MAX_BEHIND:
            behind[name] = found
    return behind


def python_projects(contents: Iterable[str]) -> dict[str, set[str]]:
    """Debian package -> the PyPI projects it has, from their metadata: python3-pil is pillow."""
    projects: dict[str, set[str]] = defaultdict(set)
    for line in contents:
        if "-info" in line:
            path, _, owners = line.strip().rpartition(" ")
            if match := _METADATA.fullmatch(path.strip()):
                projects[owners.partition(",")[0].rpartition("/")[2]].add(match[1])
    return projects


def build(
    sources: str,
    packages: str,
    projects: Mapping[str, set[str]],
    behind: Mapping[str, list[str]],
    known: Mapping[str, str],
) -> dict[str, str]:
    index: dict[str, str] = {}
    for source in paragraphs(sources):
        if source.get("Package-List") is None and "Binary" not in source:
            continue
        declared = f"{source.get('Build-Depends', '')},{source.get('Build-Depends-Arch', '')}"
        needs = native(declared, behind, known)
        if not any(need not in TOOLS for need in needs):
            continue
        names = set()
        for binary in re.split(r"[,\s]+", source.get("Binary", "")):
            names |= {f"pypi:{normal(project)}" for project in projects.get(binary, ())}
            for kind, pattern in _BINARIES.items():
                if match := pattern.fullmatch(binary):
                    names.add(f"{kind}:{normal(match[1])}")
        for path in source.get("Go-Import-Path", "").split(","):
            if path.strip():
                names.add(f"go:{path.strip().lower()}")
        for name in names:
            # Several sources can have one project: the one that needs less has less of its own
            if name not in index or len(needs) < len(index[name].split()):
                index[name] = " ".join(needs)
    for package in paragraphs(packages):
        # A crate that wraps a C library depends on it: librust-openssl-sys-dev on libssl-dev
        match = re.fullmatch(r"librust-(.+?)(?:-\d[\d.]*)?-dev", package.get("Package", ""))
        if match and (needs := native(package.get("Depends", ""), behind, known)):
            index[f"crate:{normal(match[1])}"] = " ".join(needs)
    return index


def _contents() -> Iterator[str]:
    for part in ("amd64", "all"):
        data = io.BytesIO(_download(f"{BASE}/Contents-{part}.gz"))
        with gzip.open(data, "rt", encoding="utf-8") as lines:
            yield from lines


def read_contents(
    lines: Iterable[str], names: set[str]
) -> tuple[dict[str, set[str]], dict[str, list[str]]]:
    """The PyPI projects of each package, and the headers of the packages in `names`."""
    metadata: list[str] = []
    headers: dict[str, list[str]] = defaultdict(list)
    for line in lines:
        if "-info" in line:
            metadata.append(line)
        elif line.startswith("usr/include/"):
            path, _, owners = line.strip().rpartition(" ")
            owner = owners.partition(",")[0].rpartition("/")[2]
            if owner in names:
                header = path.strip().removeprefix("usr/include/")
                headers[owner].append(header.removeprefix("x86_64-linux-gnu/"))
    return python_projects(metadata), headers


def looked_up_by(names: set[str], headers: Mapping[str, list[str]]) -> dict[str, str]:
    """How another distribution is asked for each package: by its name, when pkg-config modules or
    libraries tell what is in it, or as libleveldb-dev=leveldb/db.h, by a header of its own."""
    distro = find_distro(RECIPES)
    # openSUSE has pg_config, which these builds run, apart from the headers (seen by adjenk)
    known = {"libpq-dev": "libpq-dev=pg_config"}
    for name in names - set(known):
        if distro.files_of(name):
            known[name] = name
            continue
        for header in sorted(headers.get(name, []), key=lambda path: (path.count("/"), path)):
            if header.endswith(".h") and provider(header, distro) == name:
                known[name] = f"{name}={header}"
                break
        else:
            if headers.get(name):
                known[name] = name  # known on Debian and Ubuntu only
    return known


def main() -> None:
    packages = gzip.decompress(_download(f"{BASE}/binary-amd64/Packages.gz")).decode()
    sources = gzip.decompress(_download(f"{BASE}/source/Sources.gz")).decode()
    names = set(_DEVELOPMENT.findall(sources + packages))
    projects, headers = read_contents(_contents(), names)
    known = looked_up_by(names, headers)
    behind = behind_names(names - set(known), paragraphs(packages), known)
    index = build(sources, packages, projects, behind, known) | _ALSO
    index = {name: needs for name, needs in index.items() if name not in _NAMESAKES}
    if len(index) < MINIMUM:
        raise SystemExit(f"needs: only {len(index)} projects found, refusing to write")
    write(NEEDS, {}, index)
    kinds: dict[str, int] = defaultdict(int)
    for name in index:
        kinds[name.partition(":")[0]] += 1
    print(f"needs: {dict(sorted(kinds.items()))}, {NEEDS.stat().st_size // 1024} KiB")


if __name__ == "__main__":
    main()
