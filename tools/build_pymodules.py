"""Rebuild src/pkgpls/pymodules.txt.gz: the PyPI project and Debian's package of a Python import.

    PYTHONPATH=src python3 tools/build_pymodules.py

`import ldap` is python-ldap on PyPI, where a name that looks right can be another project or
nobody's. Debian's packages have both names: the module's folder, and the .egg-info or .dist-info
of the project it was built from. A module of a package with several projects is left out, unless
one of them has its name.
"""

from __future__ import annotations

import gzip
import io
import re
from collections import defaultdict

from build_index import _download, write
from pkgpls.pymodules import MODULES

MINIMUM = 4000
CONTENTS = "https://deb.debian.org/debian/dists/trixie/main/Contents-{}.gz"
_PLACE = r"usr/lib/python3(?:\.\d+)?/dist-packages/"
_MODULE = re.compile(
    _PLACE + r"([A-Za-z]\w*)(?:/__init__\.py|\.py|(?:\.cpython[\w-]*|\.abi3)?\.so)"
)
_PROJECT = re.compile(_PLACE + r"([\w.]+?)-\d[^/]*\.(?:egg|dist)-info(?:/(?:PKG-INFO|METADATA))?")
_NOT_ONES_OWN = {"test", "tests", "doc", "docs", "example", "examples", "setup", "conftest"}
# Where Debian builds from the sources of a project that PyPI has under another name, or has a
# module under a name of its own. None: PyPI has no such project
OVERRIDES = {
    "cv2": ("opencv-python", "python3-opencv"),
    "Crypto": ("pycryptodome", ""),
    "Cryptodome": ("pycryptodomex", "python3-pycryptodome"),
}


def plain(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def main() -> None:
    modules: dict[str, set[str]] = defaultdict(set)
    projects: dict[str, set[str]] = defaultdict(set)
    for arch in ("all", "amd64"):
        data = io.BytesIO(_download(CONTENTS.format(arch)))
        with gzip.open(data, "rt", encoding="utf-8") as lines:
            for line in lines:
                if "/dist-packages/" not in line:
                    continue
                path, _, owners = line.rstrip().rpartition(" ")
                owned = [owner.rpartition("/")[2] for owner in owners.split(",")]
                if found := _MODULE.fullmatch(path.strip()):
                    modules[found[1]].update(owned)
                elif found := _PROJECT.fullmatch(path.strip()):
                    for package in owned:
                        projects[package].add(plain(found[1]))
    index = {}
    for module, packages in modules.items():
        if module in _NOT_ONES_OWN:
            continue
        named = {package: projects[package] for package in packages if projects[package]}
        own = {package for package, found in named.items() if plain(module) in found}
        single = {next(iter(found)) for found in named.values() if len(found) == 1}
        if own:
            project = plain(module)
        elif len(single) == 1 and len(named) == 1:
            project, own = next(iter(single)), set(named)
        else:
            continue
        index[module] = f"{project} {min(own, key=lambda name: (len(name), name))}"
    index |= {module: " ".join(names).strip() for module, names in OVERRIDES.items()}
    if len(index) < MINIMUM:
        raise SystemExit(f"only {len(index)} modules found, refusing to write")
    write(MODULES, {}, index)
    print(f"{len(index)} modules, {MODULES.stat().st_size // 1024} KiB")


if __name__ == "__main__":
    main()
