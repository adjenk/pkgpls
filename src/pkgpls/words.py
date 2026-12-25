"""What a project says in its own words that it lacks.

"requires CFITSIO development metadata" was written by one author, and no list of messages will have
it. But CFITSIO is a name of the index. As an answer that is not enough: of the reports in which
nothing else was read, about half of the words that are also names are there for another reason. It
is enough to try, in a build that failed and that says by itself whether the package was the one.
"""

from __future__ import annotations

import re

from .distro import Distro
from .survey import provider

MOST = 2  # packages to try for one failure

_LACKS = re.compile(
    r"\bnot (?:be )?(?:found|find|installed|available|detected|located?)\b|\bno(?:ne)? (?:suitable"
    r"|supported|usable)\b|\bmissing\b|\brequire[sd]?\b(?!\.txt| from)|\bneeds?\b"
    r"|\bplease install\b|\binstall the\b"
    r"|\b(?:unable to|cannot|can't|could not|couldn't|did not) (?:find|locate)\b",
    re.I,
)
# Not a part of a path, of an option, of a file's name or of a call
_WORD = re.compile(r"(?<![\w./:$@=-])[A-Za-z][\w+-]*[A-Za-z0-9+](?![\w/=:]|\(\w|\.\w)")
# Lines that quote the source, or that a build says of itself
_QUOTED = re.compile(r'File "|^\s*\d* ?\||\brequired from\b|^(?:writing|reading|copying) ')
# The last ones are gigabytes, for a card that may not be here
_COMMON = frozenset(
    """apt bash boost-build build builds c check class client cmake code color command common
    compile compiler config configuration configure conda core data date debug default dependency
    dev devel development device directory docker error errors event export extension file files
    form format frame function gcc generator get glib-compile-schemas graph group header headers
    helper icon image import include info input install interface java json key kernel language
    layer level libraries library license line link linker linux list local main make memory meson
    meta metadata method mode model module modules name native network ninja node none not npm
    object option options os output package packages page path perl pip pkg-config pkgconf pkgconfig
    platform process program project python python3 release ruby rust script server set setuptools
    shell source static support system target test text the thread time tool tools type types unit
    units use user utils value variable version versions wheel
    cublas cuda cudnn cufft mkl nvcc""".split()  # noqa: SIM905
)


def _package(word: str, distro: Distro) -> str | None:
    """The package to compile with the library that has this name. FFTW is fftw3 there."""
    names = (word, f"lib{word}", *(f"{word}{number}" for number in range(2, 7)))
    found = next(filter(None, (provider(f"{name}.pc", distro) for name in names)), None)
    found = found or distro.packages.get(f"cmakepkg:{word}")
    to_compile = found and (distro.name == "arch" or {"dev", "devel"} & set(found.split("-")))
    return found if to_compile else None


def packages_named(lines: list[str], distro: Distro) -> list[str]:
    """The packages whose library is named where these lines say that something is not there."""
    found: list[str] = []
    for line in lines:
        if _LACKS.search(line) and not _QUOTED.search(line):
            words = (word.lower() for word in _WORD.findall(line))
            found += [p for word in words if word not in _COMMON and (p := _package(word, distro))]
    return list(dict.fromkeys(found))[:MOST]
