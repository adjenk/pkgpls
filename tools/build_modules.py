"""Rebuild src/pkgpls/data/modules: the packages with what languages and frameworks load by name.

    PYTHONPATH=src python3 tools/build_modules.py [DISTRO...]

A Perl module, a PHP extension, a LaTeX style, a GObject typelib or a GStreamer element is not a
library, a header or a program, so the maps of build_index.py do not have it. The distributions
publish the list of files of every package (Debian's Contents, rpm's filelists, Arch's files
database), and the path of a file says what it is. RPM and Debian also declare GStreamer's
elements. Alpine, Wolfi and Void publish no list of files: there, a Perl module and a PHP
extension are looked for under the name their packaging rules give the package, and only a package
that exists counts.
"""

from __future__ import annotations

import argparse
import gzip
import io
import re
import subprocess
import tarfile
import threading
from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping
from typing import IO, Any

import tomllib

from build_index import (
    _DEBIAN_ARCH,
    TOOLS,
    _download,
    _plain,
    _xbps_index,
    write,
)
from pkgpls.distro import DATA, PACKAGE
from pkgpls.modules import SYSTEM_PYTHON

Pairs = Iterator[tuple[str, str]]
MINIMUM = {"debian": 5000, "rpm": 2000, "arch": 5000, "apk": 100, "xbps": 100}

_TRIPLET = r"(?:(?:x86_64|aarch64)-linux-gnu/)?"
_LIB = r"usr/(?:lib|lib64|share)/"
_PYTHON = re.compile(
    r"usr/lib(?:64)?/python3(?:\.\d+)?/(?:(?:dist|site)-packages/)?"
    r"(\w+)(?:/__init__\.py|\.py|(?:\.cpython[\w-]*|\.abi3)?\.so)"
)
_PERL = re.compile(
    _LIB + _TRIPLET + r"perl(?:5|-base)?/"
    r"(?:(?:vendor_perl|core_perl|5\.[\d.]+|\w+-linux[\w-]*)/)*"
    r"((?!auto/|unicore/)\w+(?:/\w+){0,2})\.pm"
)
# kind, the file's path, and how the name is written: each group in its braces
_FILES = [
    ("typelib", re.compile(_LIB + _TRIPLET + r"girepository-1\.0/([\w.-]+)\.typelib"), "{}"),
    (
        "tex",
        re.compile(r"usr/share/(?:texlive/)?texmf(?:-dist)?/tex/(?:.*/)?([\w.+-]+\.(?:sty|cls))"),
        "{}",
    ),
    ("php", re.compile(r"usr/lib(?:64)?/(?:php[\w./-]*/|extensions/)(\w+)\.so"), "{}"),
    ("fortran", re.compile(r"usr/(?:include|lib|lib64)/(?:.*/)?([\w.-]+\.mod)"), "{}"),
    ("schema", re.compile(r"usr/share/glib-2\.0/schemas/([\w.-]+)\.gschema\.xml"), "{}"),
    ("qml5", re.compile(_LIB + _TRIPLET + r"(?:qt|qt5)/qml/([\w./]+)/qmldir"), "{}"),
    ("qml", re.compile(_LIB + _TRIPLET + r"qt6/qml/([\w./]+)/qmldir"), "{}"),
    ("dbus", re.compile(r"usr/share/dbus-1/(?:system-)?services/([\w.-]+)\.service"), "{}"),
    # Where find_package looks, which is only in a directory that starts with the name: a copy
    # inside another program is not found. Any case is read: Qt6Config.cmake, fmt-config.cmake
    (
        "cmakepkg",
        re.compile(
            _LIB + _TRIPLET + r"(?:cmake/)?([^/]+)/(?:cmake/)?([\w.+-]+?)(?:Config|-config)\.cmake"
        ),
        "{}/{}",
    ),
    ("erlang", re.compile(r"usr/lib(?:64)?/erlang/lib/[\w.-]+/ebin/(\w+)\.app"), "{}"),
    (
        "pgext",
        re.compile(r"usr/share/(?:postgresql|pgsql)/(\d+)/extension/([\w-]+?)(?:-\d+)?\.control"),
        "{}/{}",
    ),
    ("pgext", re.compile(r"usr/share/(?:postgresql|pgsql)/extension/([\w-]+)\.control"), "{}"),
]
# A cheap look before the patterns: Contents and filelists have tens of millions of lines
_WORTH = re.compile(
    r"^usr/bin/python3$|/python3\.?\d*/|/perl|girepository-1\.0/|/texmf|/php|/extensions/|\.mod$|\.gschema\.xml$"
    r"|/erlang/lib/|\.control$|/qmldir$|/dbus-1/|onfig\.cmake$"
)
_UNWANTED = re.compile(r".*(?:-(?:dbg|debug|debuginfo|debugsource|doc|docs|tests?|32bit|mini))")
_RPM_PACKAGE = re.compile(r'<package pkgid="[0-9a-f]+" name="([^"]+)" arch="(\w+)"')
_RPM_FILE = re.compile(r"<file(?: type=\"ghost\")?>/([^<]+)</file>")
_ELEMENT = re.compile(r"gstreamer1\(element-([\w.-]+)\)(?:\(\)\(64bit\))?")
_RPM_NAME = re.compile(r"<name>([^<]+)</name>")
_RPM_PROVIDE = re.compile(r'<rpm:entry name="(gstreamer1\(element-[^"]+|php-\w+)"')


# Where a release has several Pythons (openSUSE, RHEL, Amazon Linux), the package of `python3`
_DEFAULT_PYTHON = "python:"


def names_of_file(path: str) -> Iterator[str]:
    """What a file is to the language that loads it: perl:XML::Parser, typelib:Gtk-4.0."""
    if not _WORTH.search(path):
        return
    if path == "usr/bin/python3":
        yield _DEFAULT_PYTHON
    if match := _PERL.fullmatch(path):
        yield "perl:" + match[1].replace("/", "::")
    elif (match := _PYTHON.fullmatch(path)) and match[1] in SYSTEM_PYTHON:
        yield f"python:{match[1]}"
    else:
        for kind, pattern, form in _FILES:
            if match := pattern.fullmatch(path):
                name = form.format(*match.groups())
                if kind.startswith("qml"):  # QtQuick/Controls.2 is imported as QtQuick.Controls
                    name = re.sub(r"\.\d+(?=/|$)", "", name).replace("/", ".")
                if kind == "cmakepkg":
                    folder, name = name.lower().split("/")
                    if not folder.startswith(name):
                        return
                yield f"{kind}:{name}"
                return


def debian_modules(url: str) -> Pairs:
    with gzip.open(io.BytesIO(_download(url)), "rt", encoding="utf-8") as lines:
        for line in lines:
            path, _, owners = line.rstrip().rpartition(" ")
            for name in names_of_file(path.strip()):
                for owner in owners.split(","):
                    package = owner.rpartition("/")[2]
                    # PostGIS keeps its SQL apart from the library, which depends on it
                    yield name, re.sub(r"(-postgis-\d+)-scripts$", r"\1", package)


def debian_elements(packages: str) -> Pairs:
    """Debian's packages declare the GStreamer elements they have."""
    for block in packages.split("\n\n"):
        if elements := re.search(r"^Gstreamer-Elements: (.+)$", block, re.MULTILINE):
            package = re.search(r"^Package: (\S+)$", block, re.MULTILINE)
            assert package  # noqa: S101
            for element in elements[1].split(", "):
                yield f"gst:{element.strip()}", package[1]


def _rpm_metadata(base: str, kind: str) -> tuple[str, bytes]:
    if base.endswith("mirror.list"):
        base = _download(base).decode().split()[0].rstrip("/")
    repomd = _download(f"{base}/repodata/repomd.xml").decode()
    match = re.search(rf"repodata/(?:[0-9a-f]+-)?{kind}\.xml\.(zst|gz|xz)", repomd)
    if not match:
        raise SystemExit(f"no {kind} index in {base}")
    return match[1], _download(f"{base}/{match[0]}")


def rpm_modules(base: str, arch: str = "x86_64") -> Pairs:
    package: str | None = None
    for part in _unpacked(*_rpm_metadata(base, "filelists"), b"<file", b"<package "):
        for piece in re.findall(r"<(?:package |file)[^>]*>[^<]*(?:</file>)?", part):
            if match := _RPM_PACKAGE.match(piece):
                package = match[1] if match[2] in (arch, "noarch") else None
            elif package and (file := _RPM_FILE.match(piece)):
                for name in names_of_file(file[1]):
                    yield name, package
    # Elements and PHP's extensions are declared: json is inside php-common
    for part in _unpacked(*_rpm_metadata(base, "primary"), b"<package type="):
        for block in part.split("<package type=")[1:]:
            owner = _RPM_NAME.search(block)
            assert owner  # noqa: S101
            for provide in _RPM_PROVIDE.findall(block):
                if element := _ELEMENT.match(provide):
                    yield f"gst:{element[1]}", owner[1]
                elif provide.startswith("php-"):
                    yield f"php:{provide[4:].lower()}", owner[1]


def _unpacked(packed: str, data: bytes, *tags: bytes) -> Iterator[str]:
    """An index in parts: openSUSE's list of files is over two gigabytes, some of it in one line."""
    command = {"zst": ["zstd", "-dc"], "gz": ["gzip", "-dc"], "xz": ["xz", "-dc"]}[packed]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as unpack:  # noqa: S603
        assert unpack.stdin and unpack.stdout  # noqa: S101
        threading.Thread(target=_feed, args=(unpack.stdin, data), daemon=True).start()
        yield from _parts(unpack.stdout, *tags)
    if unpack.returncode:
        raise SystemExit(f"{command[0]} could not unpack an index")


def _parts(stream: IO[bytes], *tags: bytes, size: int = 1 << 20) -> Iterator[str]:
    """The text in parts that each start at one of the tags, so that nothing is cut in two."""
    rest = b""
    while block := stream.read(size):
        rest += block
        cut = max(0, *(rest.rfind(tag) for tag in tags))
        yield rest[:cut].decode()
        rest = rest[cut:]
    yield rest.decode()


def _feed(pipe: Any, data: bytes) -> None:
    with pipe:
        pipe.write(data)


def arch_modules(url: str) -> Pairs:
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
                    for name in names_of_file(line):
                        yield name, names[directory]


def by_convention(packages: Iterable[str], known: Iterable[str]) -> Pairs:
    """Perl modules and PHP extensions that other distributions have, under the names Alpine
    (perl-xml-parser, php84-gd), Wolfi (php-8.4-gd) and Void (perl-XML-Parser) give them."""
    lower = {package.lower(): package for package in packages}
    extensions: dict[str, list[str]] = defaultdict(list)
    for package in packages:
        if match := re.fullmatch(r"php-?[\d.]*-(?:pecl-)?(\w+)", package):
            extensions[match[1]].append(package)
    for name in known:
        kind, _, own = name.partition(":")
        if kind == "perl" and (found := lower.get(f"perl-{own.replace('::', '-').lower()}")):
            yield name, found
        elif kind == "php":
            for package in extensions.get(own, []):
                yield name, package


def _rank(name: str, package: str, python: str) -> tuple[bool, bool, bool, int, str, list[int]]:
    package = package.partition("@")[0]
    own = _plain(re.sub(r"^\w+:|\.(?:sty|cls|mod)$", "", name))
    return (
        _UNWANTED.fullmatch(package) is not None,
        name.startswith("python:") and not package.startswith(f"{python}-"),
        own not in _plain(package),
        len(re.sub(r"\d+", "", package)),
        re.sub(r"\d+", "0", package),
        [-int(number) for number in re.findall(r"\d+", package)],
    )


def build(pairs: Iterable[tuple[str, str]], overrides: Mapping[str, str]) -> dict[str, str]:
    owners: dict[str, set[str]] = defaultdict(set)
    for name, package in pairs:
        if PACKAGE.fullmatch(package):
            owners[name].add(package)
    # python313-base owns python3 on Tumbleweed, whose modules are then in python313-*
    default = min(owners.pop(_DEFAULT_PYTHON, {"python3"}), key=len).partition("-")[0]
    index = {
        name: min(packages, key=lambda package: _rank(name, package, default))
        for name, packages in owners.items()
    }
    return {**index, **overrides}


def read_modules(distro: Mapping[str, Any], known: Iterable[str]) -> Pairs:
    form = distro["format"]
    if form == "rpm":
        have = set()
        for url in distro["urls"]:
            for name, package in rpm_modules(url):
                have.add(name)
                yield name, package
        for repository, urls in distro.get("extra", {}).items():
            before = set(have)
            for url in urls:
                for name, package in rpm_modules(url):
                    if name not in before:
                        have.add(name)
                        yield name, f"{package}@{repository}"
    elif form == "arch":
        for url in distro["urls"]:
            yield from arch_modules(url)
    elif form == "apk":
        for url in distro["urls"]:
            with tarfile.open(fileobj=io.BytesIO(_download(url)), mode="r:gz") as tar:
                index = tar.extractfile("APKINDEX")
                assert index is not None  # noqa: S101
                text = index.read().decode()
            yield from by_convention(re.findall(r"^P:(.+)$", text, re.MULTILINE), known)
            for block in text.split("\n\n"):
                owner = re.search(r"^P:(.+)$", block, re.MULTILINE)
                for module in re.findall(r"\bpy3(?:\.\d+)?:(\w+)", block):
                    if owner and module in SYSTEM_PYTHON:
                        yield f"python:{module}", owner[1]
    elif form == "xbps":
        for url in distro["urls"]:
            yield from by_convention(_xbps_index(io.BytesIO(_download(url))), known)
    else:
        published: set[str] = set()
        elements: list[tuple[str, str]] = []
        for url in distro["urls"]:
            base = url.rpartition("/")[0]
            for component in distro.get("components", []):
                text = gzip.decompress(
                    _download(f"{base}/{component}/binary-{_DEBIAN_ARCH['x86_64']}/Packages.gz")
                ).decode()
                published |= set(re.findall(r"^Package: (\S+)$", text, re.MULTILINE))
                elements += debian_elements(text)
            if not distro.get("components"):
                with_elements = f"{base}/binary-amd64/Packages.gz"
                if not elements:
                    elements += debian_elements(gzip.decompress(_download(with_elements)).decode())
            for name, package in debian_modules(url):
                if not published or package in published:
                    yield name, package
        yield from elements


def main() -> None:
    distros = tomllib.loads((TOOLS / "distros.toml").read_text())["distro"]
    overrides = tomllib.loads((TOOLS / "module_overrides.toml").read_text())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="*", help="distros to rebuild (default: all)")
    wanted = parser.parse_args().ids
    if unknown := set(wanted) - {distro["id"] for distro in distros}:
        parser.error(f"not in distros.toml: {', '.join(sorted(unknown))}")
    folder = DATA / "modules"
    folder.mkdir(exist_ok=True)
    known: set[str] = set()
    # Those that go by the names in the others come last
    for distro in sorted(distros, key=lambda distro: distro["format"] in ("apk", "xbps")):
        name: str = distro["id"]
        if wanted and name not in wanted:
            continue
        if distro["format"] in ("apk", "xbps") and not known:
            for path in folder.glob("*.txt.gz"):
                lines = gzip.decompress(path.read_bytes()).decode().split("\n")[1:-1]
                known |= {line.partition("\t")[0] for line in lines}
        own = overrides.get(name.partition(":")[0], {}) | overrides.get(name, {})
        index = build(read_modules(distro, known), own)
        if distro["format"] not in ("apk", "xbps"):
            known |= index.keys()
        if len(index) < MINIMUM[distro["format"]]:
            raise SystemExit(f"{name}: only {len(index)} modules found, refusing to write")
        path = folder / f"{name.replace(':', '-')}.txt.gz"
        write(path, {}, index)
        kinds: dict[str, int] = defaultdict(int)
        for entry in index:
            kinds[entry.partition(":")[0]] += 1
        print(f"{name}: {dict(sorted(kinds.items()))}, {path.stat().st_size // 1024} KiB")


if __name__ == "__main__":
    main()
