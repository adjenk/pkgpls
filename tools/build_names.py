"""Rebuild src/pkgpls/names.txt.gz: what other distributions call Debian's development packages.

    PYTHONPATH=src python3 tools/build_names.py [DISTRO...]

The maps have the headers that people ask for, not all of them, so a package that is only in the
recipes of needs.txt.gz, such as libpari-dev, had no equivalent elsewhere and was taken for not
packaged. Here every header and every lib*.so of those packages is looked up in the lists of files
that the distributions publish. A package is the same if it has most of them, or if it has the same
name (libpari-dev, pari-devel) and one of them: neither a name nor a common file is enough alone.
Alpine, Wolfi and Void publish no list of files, and are left out.
"""

from __future__ import annotations

import argparse
import gzip
import io
import re
import tarfile
from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping
from typing import Any

import tomllib

from build_index import _DEBIAN_ARCH, TOOLS, _download, write
from build_modules import _RPM_PACKAGE, _UNWANTED, _rpm_metadata, _unpacked
from pkgpls.distro import PACKAGE, find_distro, read_table
from pkgpls.needs import _NEEDS, NEEDS, RECIPES
from pkgpls.survey import NAMED, NAMES, provider

Files = Iterator[tuple[str, str]]
_TRIPLET = re.compile(r"(?<=/)(?:x86_64-linux-gnu|x86_64-suse-linux)/")
# Two directories at most: Debian has x86_64-linux-gnu/blas/libblas.so
_LIBRARY = re.compile(r"usr/lib(?:64)?/(?:[\w.+-]+/){0,2}(lib[\w.+-]+\.so)")
_RPM_PIECE = re.compile(
    r'<package pkgid="[0-9a-f]+" name="[^"]+" arch="\w+"'
    r'|<file(?: type="ghost")?>/usr/(?:include|lib64|lib)/[^<]+'
)
# RPM distributions have many versions of LLVM at once, and only the old ones in these directories
AMBIGUOUS = {"llvm-dev"}
MINIMUM = 500  # headers and libraries found again in a release


def item(path: str) -> str | None:
    """A header by its path in the include directory, or lib*.so by its name."""
    if path.startswith("usr/include/"):
        path = _TRIPLET.sub("", path)
        return path.removeprefix("usr/include/") if re.search(r"\.h(?:pp|xx|h)?$", path) else None
    library = _LIBRARY.fullmatch(path)
    return library[1] if library else None


def stem(package: str) -> str:
    """pari for libpari-dev and pari-devel. A version stays: blosc2 is not blosc."""
    return re.sub(r"^lib|-(?:dev|devel)$", "", package.partition("@")[0].lower())


def numbers(package: str) -> list[str]:
    return re.findall(r"\d+", package.partition("@")[0])


def same(
    wanted: Mapping[str, set[str]], owners: Mapping[str, set[str]], base: Mapping[str, set[str]]
) -> dict[str, str]:
    """Debian's name -> the package of this release, for those that share enough. `owners` says who
    has each item, and `base` who has a file with that name in any directory."""
    found = {}
    for name, items in wanted.items():
        score: dict[str, int] = defaultdict(int)
        alike, linked = set(), set()
        for one in items:
            for package in owners.get(one, ()):
                score[package] += 1
                if one.endswith(".so"):
                    linked.add(package)
            file = one.rpartition("/")[2]
            alike |= {p for p in base.get(file, ()) if stem(p) == stem(name)}
        # Under another name: two thirds of it, with a library of it if it has any. minimap2 has
        # the headers of klib inside, and is not klib
        library = any(one.endswith(".so") for one in items)
        most = {
            p
            for p, count in score.items()
            if 3 * count >= 2 * len(items) and (p in linked or not library)
        }
        # libdb5.3-dev is not libdb-4_8-devel, whose headers have the same names
        most = {
            p
            for p in most | alike
            if (not (numbers(p) and numbers(name)) or numbers(p) == numbers(name))
            # llvm-libs is to run programs, even where it has the libLLVM.so that links them
            and not p.partition("@")[0].endswith("-libs")
        }
        if most:
            found[name] = min(
                most,
                key=lambda p: ("@" in p, stem(p) != stem(name), -score[p], len(p), p),
            )
    return found


def debian_files(url: str) -> Files:
    with gzip.open(io.BytesIO(_download(url)), "rt", encoding="utf-8") as lines:
        for line in lines:
            if line.startswith(("usr/include/", "usr/lib/")):
                path, _, packages = line.rstrip().rpartition(" ")
                for owner in packages.split(","):
                    yield path.strip(), owner.rpartition("/")[2]


def rpm_files(base: str) -> Files:
    package: str | None = None
    for part in _unpacked(*_rpm_metadata(base, "filelists"), b"<file", b"<package "):
        for piece in _RPM_PIECE.findall(part):
            if match := _RPM_PACKAGE.match(piece):
                package = match[1] if match[2] in ("x86_64", "noarch") else None
            elif package:
                yield piece.partition(">/")[2], package


def arch_files(url: str) -> Files:
    with tarfile.open(fileobj=io.BytesIO(_download(url)), mode="r:gz") as tar:
        names: dict[str, str] = {}
        for member in tar:
            directory, _, kind = member.name.rpartition("/")
            file = tar.extractfile(member) if member.isfile() else None
            if file is None:
                continue
            lines = file.read().decode().splitlines()
            if kind == "desc":
                names[directory] = lines[lines.index("%NAME%") + 1]
            elif kind == "files":
                for line in lines:
                    yield line, names[directory]


def files_of(distro: Mapping[str, Any]) -> Files:
    if distro["format"] == "arch":
        for url in distro["urls"]:
            yield from arch_files(url)
    elif distro["format"] == "rpm":
        for url in distro["urls"]:
            yield from rpm_files(url)
        for repository, urls in distro.get("extra", {}).items():
            for url in urls:
                for path, package in rpm_files(url):
                    yield path, f"{package}@{repository}"
    else:
        for url in distro["urls"]:
            published: set[str] = set()  # Ubuntu's Contents keep packages that are gone
            for component in distro.get("components", []):
                index = f"{url.rpartition('/')[0]}/{component}/binary-{_DEBIAN_ARCH['x86_64']}"
                text = gzip.decompress(_download(f"{index}/Packages.gz")).decode()
                published |= set(re.findall(r"^Package: (\S+)$", text, re.MULTILINE))
            for path, package in debian_files(url):
                if not published or package in published:
                    yield path, package


def look(files: Iterable[tuple[str, str]], wanted: Mapping[str, set[str]]) -> dict[str, str]:
    items = {one for every in wanted.values() for one in every}
    plain = {one.rpartition("/")[2] for one in items}
    owners: dict[str, set[str]] = defaultdict(set)
    base: dict[str, set[str]] = defaultdict(set)
    for path, package in files:
        file = path.rpartition("/")[2]
        if file not in plain or _UNWANTED.fullmatch(package) or not PACKAGE.fullmatch(package):
            continue
        if one := item(path):
            base[file].add(package)
            if one in items:
                owners[one].add(package)
    if len(owners) < MINIMUM:
        raise SystemExit(f"only {len(owners)} files found again, refusing to write")
    return same(wanted, owners, base)


def main() -> None:
    distros = tomllib.loads((TOOLS / "distros.toml").read_text())["distro"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="*", help="distros to rebuild (default: all)")
    ids = parser.parse_args().ids
    table = read_table(NEEDS, _NEEDS)[0]
    # Those with a header of their own (libleveldb-dev=leveldb/db.h) are looked up by it
    needs = {
        need for all_ in table.values() for need in all_.split() if "=" not in need
    } - AMBIGUOUS
    wanted: dict[str, set[str]] = defaultdict(set)
    recipes = next(distro for distro in distros if distro["id"] == RECIPES)
    for path, package in files_of(recipes):
        if package in needs and (one := item(path)):
            wanted[package].add(one)
    print(f"{len(wanted)} of {len(needs)} packages have headers or libraries")
    index: dict[str, dict[str, str]] = defaultdict(dict)
    if ids and NAMES.exists():
        for name, line in read_table(NAMES, NAMED)[0].items():
            index[name] = dict(pair.split("=") for pair in line.split())
    NAMES.unlink(missing_ok=True)  # so that provider says what the maps know without it
    for distro in distros:
        id_ = distro["id"]
        if distro["format"] in ("apk", "xbps") or id_ == RECIPES or (ids and id_ not in ids):
            continue
        here = find_distro(id_)
        unknown = {n: items for n, items in wanted.items() if not provider(f"package:{n}", here)}
        found = look(files_of(distro), unknown)
        for name in unknown:
            index[name].pop(id_, None)
        for name, package in found.items():
            index[name][id_] = package
        print(f"{id_}: {len(unknown)} had no answer, {len(found)} found", flush=True)
        # Those under another name are the ones worth reading
        print("  " + " ".join(f"{n}={p}" for n, p in sorted(found.items()) if stem(n) != stem(p)))
    lines = {n: " ".join(f"{d}={p}" for d, p in sorted(v.items())) for n, v in index.items() if v}
    write(NAMES, {}, lines)
    print(f"{len(lines)} names, {NAMES.stat().st_size // 1024} KiB")


if __name__ == "__main__":
    main()
