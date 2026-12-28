"""What a program also lacks, when its error names only the first thing that is missing.

The loader, Python and a C compiler all stop at the first library or header that is not there. An
agent then installs one package, runs the program again and meets the next, or answers with the
first alone. So the file that failed is read here for the others: nothing of it is run.
"""

from __future__ import annotations

import contextlib
import re
from collections.abc import Iterable, Iterator
from pathlib import Path
from shutil import which

from .scan import find_missing, is_installed, scan

MAX_FILES = 4
MAX_READ = 1 << 20
_TRACEBACK = re.compile(r'^\s*File "([^"\n]{1,1000}\.py)", line \d', re.MULTILINE)
_LOADER = re.compile(r"^(?:.*?: )??([^\s:]{1,1000}): error while loading shared libraries: ", re.M)
_COMPILED = re.compile(
    r"^\s*([^\s:]{1,1000}\.(?:c|cc|cpp|cxx|C|h|hh|hpp|hxx)):\d+(?::\d+)?: fatal error: "
    r"[^\n]{1,300}(?:No such file|file not found)",
    re.MULTILINE,
)
# Python's own modules and the projects from pip: what they open by name is often optional
_NOT_THE_USERS = re.compile(r"/(?:site|dist)-packages/|^/usr/(?!local/|src/)|/lib/python\d")
_LIBRARY = re.compile(r"lib[^/]+\.so\.\d[\w.]*")
_DIRECTIVE = re.compile(r"^[ \t]*#[ \t]*(\w+)[ \t]*(.*)$", re.MULTILINE)
_INCLUDED = re.compile(r"<([\w.+/-]{1,200}\.(?:h|hh|hpp|hxx))>")
HEADERS = (Path("/usr/include"), Path("/usr/local/include"))
COMPILERS = Path("/usr/lib/gcc")


# Without make or the compiler nothing began, so the project itself is read
_BUILDERS = {"bin:make", "bin:gmake", "bin:gcc", "bin:cc", "bin:g++", "bin:c++"}
_MAKEFILES = ("GNUmakefile", "makefile", "Makefile")  # the order in which make looks
_IN_MAKEFILE = re.compile(r"^\s*(ifeq|ifneq|ifdef|ifndef|endif)\b")
_LINKED = re.compile(r"(?<!\S)-l([\w.+-]{1,80})(?!\S)")
_COMPILER = re.compile(r"^\t\s*[@-]?(gcc|g\+\+|cc|c\+\+|clang|clang\+\+)\s", re.MULTILINE)
MAX_SOURCES = 40


def also_missing(
    output: str, cwd: str, arch: str, libc: str, names_found: Iterable[str] = ()
) -> list[str]:
    """The libraries and headers that the files which failed ask for, and this machine lacks."""
    folder = Path(cwd)
    names: list[str] = []
    with contextlib.suppress(OSError, ValueError, RecursionError):
        for path in _files(_TRACEBACK.findall(output), folder):
            if not _NOT_THE_USERS.search(str(path)):
                names += _of_python(path, arch, libc)
        for path in _files(_LOADER.findall(output), folder):
            names += _of_program(path, arch, libc)
        for path in _files(_COMPILED.findall(output), folder):
            names += _of_source(path)
        if _BUILDERS & {*names_found}:
            names += _of_project(folder)
    return list(dict.fromkeys(names))


def _files(named: Iterable[str], folder: Path, most: int = MAX_FILES) -> Iterator[Path]:
    for name in list(dict.fromkeys(named))[-most:]:
        path = folder / name
        if path.is_file():  # not a FIFO, which would block
            yield path


def _directories() -> list[Path]:
    from .distro import library_directories

    return library_directories()


def _of_python(path: Path, arch: str, libc: str) -> list[str]:
    opened = scan([path], arch=arch, libc=libc).opened
    here = [*_directories(), path.parent]
    return [n for n in opened if _LIBRARY.fullmatch(n) and not is_installed(n, here)]


def _of_program(path: Path, arch: str, libc: str) -> list[str]:
    needs = scan([path], arch=arch, libc=libc).needs
    return list(find_missing(needs, arch=arch, directories=_directories()))


def _of_source(path: Path) -> list[str]:
    """The headers in <> that are read whatever is defined. What an #if holds may not be asked."""
    with path.open(encoding="utf-8", errors="replace") as file:
        text = re.sub(r"/\*.*?\*/", " ", file.read(MAX_READ), flags=re.DOTALL)
    depth = 0
    guard = path.suffix.startswith(".h")  # all of a header is inside one
    found = []
    for kind, rest in _DIRECTIVE.findall(text):
        if kind in ("if", "ifdef", "ifndef"):
            if guard and kind == "ifndef" and not depth:
                guard = False
            else:
                depth += 1
        elif kind == "endif":
            depth = max(0, depth - 1)
        elif kind == "include" and not depth and (name := _INCLUDED.match(rest)):
            found.append(name[1])
    return [name for name in found if not _has_header(name)]


def _of_project(folder: Path) -> list[str]:
    """What the makefile here links with, and what the sources beside it include."""
    makefile = next((folder / n for n in _MAKEFILES if (folder / n).is_file()), None)
    if not makefile:
        return []
    with makefile.open(encoding="utf-8", errors="replace") as file:
        text = file.read(MAX_READ)
    depth, lines = 0, []
    for line in text.splitlines():
        if inside := _IN_MAKEFILE.match(line):
            depth = max(0, depth + (-1 if inside[1] == "endif" else 1))
        elif not depth:
            lines.append(line.partition("#")[0])
    text = "\n".join(lines)
    names = [f"bin:{name}" for name in _COMPILER.findall(text) if not which(name)]
    here = _directories()
    names += [
        f"-l{name}"
        for name in _LINKED.findall(text)
        if not any((d / f"lib{name}{end}").is_file() for d in here for end in (".so", ".a"))
    ]
    sources = sorted(p for p in folder.glob("*.c*") if p.suffix in (".c", ".cc", ".cpp", ".cxx"))
    for path in _files((str(p) for p in sources[:MAX_SOURCES]), folder, MAX_SOURCES):
        names += _of_source(path)
    return names


def _has_header(name: str) -> bool:
    """Also in a folder of a project, as cairo/cairo.h, which pkg-config gives to the compiler."""
    folders = [*HEADERS, *(one for top in HEADERS for one in top.glob("*-linux-*"))]
    folders += COMPILERS.glob("*/*/include")
    return any(
        (folder / name).is_file() or next(folder.glob(f"*/{name}"), None) for folder in folders
    )
