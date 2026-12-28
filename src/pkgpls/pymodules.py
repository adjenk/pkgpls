"""What a Python import that failed is called: on PyPI, and in Debian and Ubuntu.

`import ldap` is python-ldap on PyPI, where ldap is a placeholder and serial another project. The
map is Debian's own, see tools/build_pymodules.py. Python stops at the first import that fails, so
the file is parsed, and not run, for the others.
"""

from __future__ import annotations

import ast
import contextlib
import functools
import os
import re
import sys
from collections.abc import Sequence
from pathlib import Path

from .distro import PACKAGES, Table, read_table
from .modules import SYSTEM_PYTHON

MODULES = Path(__file__).parent / "pymodules.txt.gz"
MAX_READ = 1 << 20
_FAILED = re.compile(r"ModuleNotFoundError: No module named ['\"]([A-Za-z]\w*)(?:\.[\w.]+)?['\"]")
_FILE = re.compile(r'^\s*File "([^"\n]{1,1000}\.py)", line \d', re.MULTILINE)
_INSTALLED = re.compile(r"/(?:site|dist)-packages/|/lib/python\d")
_VIRTUAL = re.compile(r"(?:^|[\s;&|/])(?:\.?venv|env|virtualenv)/bin/|\b(?:uv|poetry|pipenv) run\b")


@functools.lru_cache(maxsize=1)
def _table() -> Table:
    return read_table(MODULES, PACKAGES)[0]


def known_as(module: str) -> tuple[str, str]:
    """(PyPI project, Debian package) of an import, each empty when it is not known."""
    project, _, package = (_table().get(module) or "").partition(" ")
    return project, package


def modules_missing(output: str, cwd: str) -> list[str]:
    """The modules that failed to import, and the others that the same file asks for."""
    failed = [m for m in dict.fromkeys(_FAILED.findall(output)) if m not in SYSTEM_PYTHON]
    if not failed:
        return []
    others: list[str] = []
    for name in list(dict.fromkeys(_FILE.findall(output)))[-3:]:
        path = Path(cwd) / name
        if not _INSTALLED.search(name):
            with contextlib.suppress(OSError, ValueError, SyntaxError, RecursionError):
                if path.is_file():  # not a FIFO, which would block
                    others += _imports(path)
    known = [m for m in others if m not in failed and known_as(m)[0] and not _is_here(m)]
    return list(dict.fromkeys(failed + known))


def in_virtualenv(command: str, output: str) -> bool:
    return bool(os.environ.get("VIRTUAL_ENV") or _VIRTUAL.search(command + "\n" + output))


def _imports(path: Path) -> list[str]:
    """Those at the top of the file. One in a try or a function may not be needed."""
    with path.open("rb") as file:
        tree = ast.parse(file.read(MAX_READ))
    found: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            found.append(node.module)
    names = dict.fromkeys(name.partition(".")[0] for name in found)
    beside = path.parent
    return [
        name
        for name in names
        if name not in sys.stdlib_module_names
        and not (beside / f"{name}.py").exists()
        and not (beside / name).is_dir()
    ]


def _is_here(module: str) -> bool:
    """In any Python of this machine: one that may be there is not called missing."""
    home = Path(os.environ.get("VIRTUAL_ENV") or Path.home() / ".local")
    places = [Path("/usr/lib/python3/dist-packages")]
    for top in (Path("/usr/lib"), Path("/usr/lib64"), Path("/usr/local/lib"), home / "lib"):
        places += [*top.glob("python3*/site-packages"), *top.glob("python3*/dist-packages")]
    return any(
        (place / module).is_dir()
        or (place / f"{module}.py").is_file()
        or next(place.glob(f"{module}.*.so"), None)
        for place in places
    )


def advice(
    modules: Sequence[str], release: str, installable: Sequence[str], virtual: bool, sudo: str
) -> str:
    """`installable`: Debian's packages that this machine's repositories have."""
    names = {module: known_as(module) for module in modules}
    known = {module: both for module, both in names.items() if both[0]}
    if not known:
        return ""
    lines = [f"pkgpls: the Python module{'s'[: len(modules) > 1]} {', '.join(modules)} "]
    lines[0] += "are missing." if len(modules) > 1 else "is missing."
    lines.append(
        "What to install is not always the name of the import, and on PyPI that name can be"
        " another project: "
        + "; ".join(f"{module} is {project} on PyPI" for module, (project, _) in known.items())
        + "."
    )
    projects = " ".join(sorted({project for project, _ in known.values()}))
    packages = sorted({package for _, package in known.values() if package in installable})
    if packages and not virtual:
        lines += [f"For the system's Python of {release}, from its own signed repositories:"]
        install = f"{sudo}apt-get install -y --no-remove --no-install-recommends"
        lines.append(f"{install} {' '.join(packages)}")
        if rest := [p for p, package in known.values() if package not in packages]:
            lines.append(f"Not packaged there: {', '.join(rest)}.")
    lines.append(f"In a virtual environment: python -m pip install {projects}")
    if unknown := [module for module in modules if module not in known]:
        lines.append(f"pkgpls does not know what has {', '.join(unknown)}.")
    lines.append("This is checked already: the pkgpls tools have nothing to add for these names.")
    return "\n".join(lines)
