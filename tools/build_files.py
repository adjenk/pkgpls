"""Rebuild src/pkgpls/data/files: the headers and libraries that the other maps have no answer for.

    PYTHONPATH=src python3 tools/build_files.py [DISTRO...]

build_index.py finds the package of a header through its pkg-config module, which has the same name
everywhere. Many libraries have no module: giac, pari, openjpeg's own header. This reads the list of
files of every package, where the distribution publishes one, and keeps `dev:giac/` and `dev:-lgiac`
with their package, only where one package has them and `provider` says nothing, or gives a package
that does not have the library that the linker looks for.
"""

from __future__ import annotations

import argparse
import gzip
import io
import re
import tarfile
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping
from typing import Any

import tomllib

from build_index import _DEV_SUFFIXES, _LINK, TOOLS, _download, _prefixes, _related, write
from build_modules import _RPM_FILE, _RPM_PACKAGE, _rpm_metadata, _unpacked
from pkgpls import survey
from pkgpls.distro import DATA, PACKAGE, Distro, find_distro
from pkgpls.survey import provider

_TRIPLET = r"(?:(?:x86_64|aarch64)-linux-gnu/)?"
_HEADER = re.compile(r"usr/include/" + _TRIPLET + r"(\S+\.(?:h|hh|hpp|hxx|H))")
_LINK_64 = re.compile(_LINK.pattern.replace("usr/lib/", "usr/lib(?:64)?/"))
_WORTH = re.compile(r"usr/include/|usr/lib(?:64)?/(?:[\w-]+-linux-gnu/)?lib[^/]+\.so$")
_UNWANTED = re.compile(
    r".*(?:-(?:dbg|debug|debuginfo|debugsource|doc|docs|tests?|32bit|mini|cross))"
)
# Where MPI is in a folder of its own, its package is of no use without its compiler on the PATH
_MPI = re.compile(r"(?:mpich|openmpi)[\w.-]*/")
MINIMUM = 200
MOST = 150
# Files that any project can have, whatever package also has one
_NAMES = """
    version config configure common util utils types error errors debug test tests log logging
    list string main global globals platform export exports defs macros base core api internal
    private include features settings options
"""
_GENERIC = set(_NAMES.split())
# Two releases of Boost do not install together, and the name without a version is the default one
_BOOST = re.compile(r"^(libboost-?[a-z-]*?)-?[\d.]+-dev$")


def name_of_file(path: str) -> str:
    """giac/giac.h or -lgiac, or nothing."""
    if not _WORTH.match(path):
        return ""
    if link := _LINK_64.fullmatch(path):
        return f"-l{link[1]}"
    header = _HEADER.fullmatch(path)
    return header[1] if header else ""


def files_of(distro: Mapping[str, Any]) -> Iterator[tuple[str, str]]:
    """Path without the first slash, and package."""
    extra = [(url, f"@{name}") for name, urls in distro.get("extra", {}).items() for url in urls]
    for url, repository in [*((url, "") for url in distro["urls"]), *extra]:
        if distro["format"] == "debian":
            with gzip.open(io.BytesIO(_download(url)), "rt", encoding="utf-8") as lines:
                for line in lines:
                    if line.startswith(("usr/include/", "usr/lib/")):
                        path, _, owners = line.rstrip().rpartition(" ")
                        for owner in owners.split(","):
                            yield path.strip(), owner.rpartition("/")[2]
        elif distro["format"] == "rpm":
            package = ""
            for part in _unpacked(*_rpm_metadata(url, "filelists"), b"<file", b"<package "):
                for piece in re.findall(r"<(?:package |file)[^>]*>[^<]*(?:</file>)?", part):
                    if match := _RPM_PACKAGE.match(piece):
                        package = match[1] if match[2] in ("x86_64", "noarch") else ""
                    elif package and (file := _RPM_FILE.match(piece)):
                        yield file[1], package + repository
        else:
            with tarfile.open(fileobj=io.BytesIO(_download(url)), mode="r:gz") as tar:
                package = ""
                for member in tar:
                    entry = tar.extractfile(member) if member.isfile() else None
                    if entry and member.name.endswith("/desc"):
                        package = entry.read().decode().split("%NAME%\n")[1].split("\n")[0]
                    elif entry and member.name.endswith("/files"):
                        for path in entry.read().decode().splitlines():
                            yield path, package


def published_in(distro: Mapping[str, Any]) -> set[str]:
    """The packages that still exist, as Ubuntu's list of files keeps old ones."""
    found: set[str] = set()
    for url in distro["urls"]:
        for component in distro.get("components", []):
            packages = _download(f"{url.rpartition('/')[0]}/{component}/binary-amd64/Packages.gz")
            text = gzip.decompress(packages).decode()
            found |= set(re.findall(r"^Package: (\S+)$", text, re.MULTILINE))
    return found


def owners_of(files: Iterable[tuple[str, str]]) -> dict[str, dict[str, str]]:
    """Name -> its packages, each with a file of that name to ask `provider` for. A header is there
    by its own name and by each of its directories, and also without the first of them if that is
    of its library alone: openjpeg-2.5/openjpeg.h."""
    direct: dict[str, dict[str, str]] = defaultdict(dict)
    below: dict[str, dict[str, str]] = defaultdict(dict)
    for path, package in files:
        name = name_of_file(path)
        if not name or _UNWANTED.fullmatch(package.partition("@")[0]) or _MPI.match(name):
            continue
        for prefix in [name] if name.startswith("-l") else _prefixes(name):
            direct[prefix].setdefault(package, name)
        folder, inner = name.partition("/")[::2]
        stem = inner.partition(".")[0]
        if inner and "/" not in inner and (_related(stem, folder) or len(stem) >= 10):
            below[inner].setdefault(package, inner)
    return {**below, **direct}


def _only(packages: Iterable[str]) -> str:
    """The one package, or the one that is to develop with. One in the release's own repositories
    comes before others."""
    names = list(packages)
    names = [n for n in names if "@" not in n] or names
    develop = [n for n in names if n.partition("@")[0].endswith(_DEV_SUFFIXES[:2])]
    names = develop or names
    # libpng12-compat-devel and libpng16-compat-devel: the newest of one library
    if len({re.sub(r"[\d._]+", "", n) for n in names}) == 1:
        return max(names, key=lambda n: [int(number) for number in re.findall(r"\d+", n)])
    return ""


def _telling(name: str, packages: Mapping[str, str]) -> bool:
    """Whether a build that lacks this name lacks a library. utils.h or common/ is more often a
    file of the project itself that was not made, and there a wrong answer costs more than none."""
    if name.startswith("-l"):
        # The driver must be of the version of the kernel's, and those written by hand have a reason
        own = name[2:]
        by_hand = name in survey._DEVELOPMENT or re.sub(r"\d+$", "", own) in survey._DEVELOPMENT
        return not by_hand and not survey.DRIVER_LIBRARY.fullmatch(f"lib{own}.so")
    first = name.partition("/")[0].rpartition(".")[0] or name.partition("/")[0]
    if first.lower() in _GENERIC and name.count("/") < 2:
        return False
    whole = "/" in name.rstrip("/") and not name.endswith("/")
    if any(_related(re.sub(r"-devel$|-dev$", "", p.partition("@")[0]), first) for p in packages):
        return len(first) > 2
    alone = not whole and name in packages.values()
    return whole or (len(first) >= 10 and (alone or name.endswith("/")))


def missing(owners: Mapping[str, Mapping[str, str]], distro: Distro) -> dict[str, str]:
    """What `provider` does not know, each under its shortest name."""
    found: dict[str, str] = {}
    for name in sorted(owners, key=lambda name: (name.count("/"), not name.endswith("/"), name)):
        package = _only(owners[name])
        if not package or not PACKAGE.fullmatch(package) or not _telling(name, owners[name]):
            continue
        if any(f"dev:{prefix}" in found for prefix in _prefixes(name)[:-1]):
            continue
        now = provider(owners[name][package], distro)
        package = _BOOST.sub(r"\1-dev", package)
        wrong = name.startswith("-l") and now not in (package, *owners[name])
        if not now or wrong:
            found[f"dev:{name}"] = package
    # A framework of thousands of headers, in a directory that several packages share, is asked
    # for by the few that everybody includes, and its size would be paid by all
    headers = Counter(package for name, package in found.items() if not name.startswith("dev:-l"))
    return {n: p for n, p in found.items() if n.startswith("dev:-l") or headers[p] <= MOST}


def main() -> None:
    headers = dict(survey._headers())
    survey._headers = lambda: headers  # type: ignore[assignment]
    distros = tomllib.loads((TOOLS / "distros.toml").read_text())["distro"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="*", help="distros to rebuild (default: all with a list)")
    wanted = parser.parse_args().ids
    for distro in distros:
        name: str = distro["id"]
        if distro["format"] in ("apk", "xbps") or (wanted and name not in wanted):
            continue
        path = DATA / "files" / f"{name.replace(':', '-')}.txt.gz"
        path.parent.mkdir(exist_ok=True)
        path.unlink(missing_ok=True)  # what it said does not count
        published = published_in(distro)
        files = (one for one in files_of(distro) if not published or one[1] in published)
        release = find_distro(name, "x86_64")
        # As a dictionary: it is asked hundreds of thousands of times here, and searched as text
        known = Distro(name, dict(release.packages), release.versions)
        found = missing(owners_of(files), known)
        if len(found) < MINIMUM:
            raise SystemExit(f"{name}: only {len(found)} names found, refusing to write")
        write(path, {}, found)
        links = sum(key.startswith("dev:-l") for key in found)
        print(
            f"{name}: {len(found) - links} headers, {links} libraries,"
            f" {path.stat().st_size // 1024} KiB",
            flush=True,
        )


if __name__ == "__main__":
    main()
