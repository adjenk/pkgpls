"""What `get` compiled, kept for the next one: another container of this machine, or of CI.

Only with a folder in PKGPLS_CACHE, for who can write there can put programs in the system of who
reads it: so one that others can write to is not used. A bundle has all that the installers of one
language left in their folders for some projects, and the packages that those libraries need. It is
for the same release of the distribution, processor and language, and it is only a first try: what
does not load after it is compiled as ever.
"""

from __future__ import annotations

import io
import json
import os
import platform
import re
import stat
import subprocess
import tarfile
import time
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from .distro import Distro
from .elf import ElfError, read_elf

VARIABLE = "PKGPLS_CACHE"
MAX_AGE = 7 * 24 * 3600  # seconds; after that there can be a newer release of each
MAX_SIZE = 500_000_000
_LANGUAGES = {
    "cran": ["Rscript", "-e", 'cat(as.character(getRversion()), .libPaths()[1], sep="\\n")'],
    "cpan": [
        "perl",
        "-MConfig",
        "-e",
        'print join "\\n", @Config{qw(version sitearch sitelib sitebin)}',
    ],
    "gem": ["ruby", "-e", "puts RbConfig::CONFIG['ruby_version'], Gem.dir, Gem.bindir"],
}
# What only a compilation wants does not come with what it made
# One `get` installs for all of its languages, and what is kept is of one
_PACKAGES = {
    "cran": re.compile(r"r-.*"),
    "cpan": re.compile(r"perl.*|lib.*-perl"),
    "gem": re.compile(r"ruby.*"),
}
_TOOLS = re.compile(
    r".*-dev(el)?|lib32.*|(gcc|g\+\+|gfortran|clang|cpp|make|cmake|patch|pkgconf|pkg-config|cpanminus"
    r"|autoconf|automake|libtool|bison|flex)(-.*)?"
)


@dataclass
class Bundle:
    kind: str
    names: list[str]
    language: str  # its version
    folders: list[str]
    packages: list[str]
    made: float
    file: str = ""


def folder(at: str | None = None) -> Path | None:
    """The one to use, if it is only of who runs this, or of root."""
    named = os.environ.get(VARIABLE, "") if at is None else at
    if not named:
        return None
    place = Path(named)
    try:
        place.mkdir(mode=0o700, parents=True, exist_ok=True)
        about = place.stat()
    except OSError:
        return None
    others = about.st_mode & (stat.S_IWGRP | stat.S_IWOTH)
    return place if about.st_uid in (0, os.getuid()) and not others else None


def _of(distro: Distro) -> str:
    return f"{distro.id.replace(':', '-')}-{platform.machine()}"


def language(kind: str) -> tuple[str, list[str]]:
    """Its version here, and the folders where its installer puts things."""
    try:
        done = subprocess.run(  # noqa: S603  # fixed words
            _LANGUAGES[kind], capture_output=True, text=True, timeout=30
        )
    except (OSError, subprocess.TimeoutExpired):
        return "", []
    version, *folders = done.stdout.splitlines() or [""]
    return version, [each for each in folders if each.startswith("/")]


def find(place: Path, distro: Distro, kind: str, names: Iterable[str]) -> Bundle | None:
    """The smallest one that has all of these."""
    wanted, found = set(names), []
    for file in place.glob(f"{_of(distro)}-{kind}-*.json"):
        try:
            bundle = Bundle(**json.loads(file.read_text()))
        except (OSError, ValueError, TypeError):
            continue
        fresh = 0 <= time.time() - bundle.made < MAX_AGE
        if fresh and wanted <= set(bundle.names) and file.with_suffix(".tar.gz").exists():
            bundle.file = str(file.with_suffix(".tar.gz"))
            found.append(bundle)
    return min(found, key=lambda bundle: (len(bundle.names), -bundle.made), default=None)


def unpack(bundle: Bundle) -> bool:
    """Whether it was for this language, and all of it went to the folders of its installer."""
    version, folders = language(bundle.kind)
    if version != bundle.language or folders != bundle.folders:
        return False
    try:
        with tarfile.open(bundle.file) as files:
            members = files.getmembers()
            if not all(_belongs(member, folders) for member in members):
                return False
            for member in members:
                files.extract(member, "/", filter="tar")
    except (OSError, EOFError, TypeError, tarfile.TarError):  # TypeError: a Python without filters
        return False
    return True


def _belongs(member: tarfile.TarInfo, folders: Sequence[str]) -> bool:
    path = os.path.normpath(f"/{member.name}")
    inside = any(path.startswith(f"{each}/") for each in folders)
    return inside and ".." not in member.name.split("/") and (member.isfile() or member.issym())


def _new(folders: Sequence[str], since: float) -> Iterator[Path]:
    seen = set()
    for top in folders:
        for at, _, names in os.walk(top):
            for name in names:
                path = Path(at, name)
                if path not in seen and path.lstat().st_ctime >= since:
                    seen.add(path)
                    yield path


def keep(
    place: Path,
    distro: Distro,
    kind: str,
    names: Sequence[str],
    since: float,
    installed: Iterable[str],
) -> Bundle | None:
    """All that came to the folders of this language since then."""
    version, folders = language(kind)
    paths = sorted(_new(folders, since))
    if not (version and paths) or sum(path.lstat().st_size for path in paths) > MAX_SIZE:
        return None
    others = [rule for language, rule in _PACKAGES.items() if language != kind]
    packages = {
        name
        for name in installed
        if not _TOOLS.fullmatch(name) and not any(rule.fullmatch(name) for rule in others)
    }
    packages |= {package for path in paths for package in _linked(path, distro)}
    bundle = Bundle(kind, sorted(names), version, folders, sorted(packages), time.time())
    stem = f"{_of(distro)}-{kind}-{time.time_ns():x}"
    archive, about = place / f"{stem}.tar.gz", place / f"{stem}.json"
    try:
        made = io.BytesIO()
        with tarfile.open(fileobj=made, mode="w:gz", compresslevel=1) as files:
            for path in paths:
                files.add(path, str(path).lstrip("/"), recursive=False)
        archive.write_bytes(made.getvalue())
        about.write_text(json.dumps(asdict(bundle)))  # the last one, so what it names is whole
    except (OSError, tarfile.TarError):
        archive.unlink(missing_ok=True)
        return None
    return bundle


def _linked(path: Path, distro: Distro) -> Iterator[str]:
    if ".so" not in path.name or path.is_symlink():
        return
    try:
        elf = read_elf(path)
    except (OSError, ElfError):
        return
    for library in elf.needed if elf else ():
        if not distro.is_libc_package(library) and (package := distro.package(library)):
            yield package
