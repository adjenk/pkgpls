"""What projects need from the system before they are built, from Debian's own build recipes.

`pypi:psycopg2` needs `libpq-dev`; another distribution's package is the one with the same files.
See tools/build_needs.py for where the map comes from.
"""

from __future__ import annotations

import contextlib
import json
import re
from collections.abc import Iterable, Iterator, Sequence
from functools import lru_cache
from pathlib import Path

from .distro import Distro, Table, read_table
from .survey import provider

NEEDS = Path(__file__).parent / "needs.txt.gz"
_NEED = r"[a-z0-9][a-z0-9.+-]*(?:=[\w./+-]+)?"
_NEEDS = re.compile(rf"{_NEED}(?: {_NEED})*")
RECIPES = "debian:13"  # the release whose recipes the map comes from
MAX_MANIFEST = 16 * 1024 * 1024
KINDS = ("pypi", "crate", "npm", "gem", "cran", "cpan", "hackage", "go")

_PYTHON_NAME = r"[A-Za-z0-9](?:[\w.-]{0,100}[A-Za-z0-9])?"
_LOCKED = r'^name = "([^"]{1,120})"'
# A manifest's file name, its kind, and what names a project in one of its lines
_MANIFESTS = [
    (re.compile(name), kind, re.compile(project))
    for name, kind, project in (
        (r".*requirements.*\.(?:txt|in)", "pypi", rf"^\s*({_PYTHON_NAME})"),
        (r"(?:poetry|uv|pdm)\.lock", "pypi", _LOCKED),
        (
            r"pyproject\.toml",
            "pypi",
            rf"[\"']({_PYTHON_NAME})(?:\[[^\]]{{0,80}}\])?\s*(?:[<>=!~;@][^\"']*)?[\"']",
        ),
        (r"Cargo\.lock", "crate", _LOCKED),
        (r"Gemfile\.lock", "gem", r"^ {4}([\w.-]{1,100}) \("),
        (r"Gemfile", "gem", r"^\s*gem [\"']([\w.-]{1,100})[\"']"),
        (r"go\.mod", "go", r"^\s*(?:require )?([\w.-]+\.[\w./-]{1,200}) v\d"),
        (r"cpanfile", "cpan", r"^\s*requires\s*[(]?\s*[\"']([\w:]{1,100})"),
        (r"DESCRIPTION", "cran", r"(?:^\w+:|^\s|,)\s*([A-Za-z][\w.]{1,60})"),
        (r".+\.cabal", "hackage", r"(?:build-depends:|,)\s*([a-zA-Z][\w-]{1,80})"),
    )
]
MAX_LINE = 2000  # a longer one is not written by hand or by a lock file
_R_FIELDS = ("Imports", "Depends", "LinkingTo")


def normal(project: str) -> str:
    """One spelling for a project: PyYAML, py_yaml; DBD::Pg, dbd-pg."""
    return re.sub(r"[-_.:]+", "-", project.lower()).strip("-")


def projects_in(path: Path) -> list[str]:
    """pypi:psycopg2, crate:openssl-sys... for a manifest or a folder that has some."""
    if path.is_dir():
        found = [one for file in sorted(path.iterdir()) if file.is_file() for one in _read(file)]
    else:
        found = _read(path)
    return list(dict.fromkeys(found))


def is_manifest(path: Path) -> bool:
    return path.name in ("package.json", "package-lock.json") or any(
        name.fullmatch(path.name) for name, _, _ in _MANIFESTS
    )


def _read(path: Path) -> list[str]:
    if not is_manifest(path):
        return []
    with path.open(encoding="utf-8", errors="replace") as file:
        text = file.read(MAX_MANIFEST)
    if path.suffix == ".json":
        return [f"npm:{normal(name)}" for name in _node(text)]
    [(kind, project)] = [
        (kind, project) for name, kind, project in _MANIFESTS if name.fullmatch(path.name)
    ][:1]
    lines: Iterable[str] = (line for line in text.splitlines() if len(line) <= MAX_LINE)
    if kind == "cran":
        lines = _r_dependencies(lines)
    return [_written(kind, match[1]) for line in lines for match in project.finditer(line)]


def _r_dependencies(lines: Iterable[str]) -> Iterator[str]:
    """The fields of a DESCRIPTION that name packages, each with the lines that continue it."""
    inside = False
    for line in lines:
        if not line[:1].isspace():
            inside = line.partition(":")[0] in _R_FIELDS
        if inside:
            yield line


def _written(kind: str, project: str) -> str:
    return f"{kind}:{project.lower() if kind == 'go' else normal(project)}"


def _node(text: str) -> Iterator[str]:
    with contextlib.suppress(ValueError, RecursionError):
        data = json.loads(text)
        if isinstance(data, dict):
            for table in ("dependencies", "devDependencies", "optionalDependencies"):
                if isinstance(names := data.get(table), dict):
                    yield from names
            if isinstance(packages := data.get("packages"), dict):
                yield from (name.rpartition("node_modules/")[2] for name in packages if name)


def named(text: str) -> str:
    """pypi:psycopg2 for a name with its kind; a bare name is Python's."""
    kind, colon, project = text.partition(":")
    return _written(kind, project) if colon and kind in KINDS else _written("pypi", text)


def needs_of(projects: Sequence[str], distro: Distro) -> dict[str, dict[str, str | None]]:
    """project -> {Debian's name: this release's package, or None}, for those that need any."""
    table = _table()
    return {
        project: {need.partition("=")[0]: _package(need, distro) for need in table[project].split()}
        for project in dict.fromkeys(projects)
        if project in table
    }


def _package(need: str, distro: Distro) -> str | None:
    """The package here for libpq-dev, or for libleveldb-dev=leveldb/db.h."""
    name, _, header = need.partition("=")
    found = provider(header or f"package:{name}", distro)
    if header and found and distro.name in ("debian", "ubuntu") and not re.search(r"\d", name):
        return name  # libboost-thread-dev, where the header is in libboost-dev
    return found or (name if distro.id == RECIPES else None)


def needs_in_words(project: str) -> list[str]:
    """What survey.provider takes for a project that needs one library, and nothing for others."""
    kind, _, name = project.partition(":")
    needs = _table().get(_written(kind, name), "").split()
    libraries = [need for need in needs if need != "pkgconf"]
    if len(libraries) != 1:
        return []
    own, _, header = libraries[0].partition("=")
    return [header or f"package:{own}"]


# What installing the packages does not settle
BESIDE = {
    "pypi:xmlsec": (
        "xmlsec loads only beside an lxml compiled with the same libxml2, not lxml's wheel:"
        " pip install --no-binary lxml --no-binary xmlsec lxml xmlsec"
    ),
    "pypi:html5-parser": (
        "html5-parser loads only beside an lxml compiled with the same libxml2, not lxml's wheel:"
        " pip install --no-binary lxml --no-binary html5-parser lxml html5-parser"
    ),
}


@lru_cache(maxsize=1)
def _table() -> Table:
    return read_table(NEEDS, _NEEDS)[0]
