"""An older release, of a package of CRAN or rubygems.org whose newest one does not get in here.

When the newest wants a newer R or Ruby than this system has, it is the last one that does not.
When it does not compile, it is the last one of the series before it, for the releases of one
series mostly want the same of the system's libraries. That is a guess: it is tried once, and said.
"""

from __future__ import annotations

import gzip
import io
import json
import re
import tarfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from http.client import HTTPException

from .sources import MAX_SOURCE, fetched
from .upstream import CRAN

MAX_READ = 8  # sources of CRAN, one for each release, to know which R it wants
_R_FIELD = re.compile(r"^(Depends|Imports|LinkingTo): (.*(?:\n[ \t].*)*)", re.M)
_NAME = re.compile(r"(?:^|,)\s*([A-Za-z][\w.]*)")
_VERSION = r"[0-9][0-9A-Za-z.-]*"


@dataclass
class Older:
    version: str
    instead_of: str  # the newest
    why: str
    address: str = ""
    brings: list[str] = field(default_factory=list)


def older(kind: str, name: str, here: str, get: Callable[[str], bytes] = fetched) -> Older | None:
    """One to try in the place of the newest, for the R or the Ruby of this version."""
    try:
        if kind == "cran":
            return _of_cran(name, here, get)
        if kind == "gem":
            return _of_gem(name, here, get)
    except (OSError, EOFError, HTTPException, ValueError, KeyError, TypeError, tarfile.TarError):
        pass
    return None


def numbers(version: str) -> list[int]:
    return [int(part) for part in re.findall(r"\d+", version)]


def allows(asked: str, here: str) -> bool:
    """Whether `>= 3.1, < 5.dev` takes this version. What is not understood does."""
    ours = numbers(here)
    for sign, wanted in re.findall(r"(>=|<=|<|>)\s*([\d.]+)", asked):
        size = max(len(ours), len(numbers(wanted)))
        mine, its = (n + [0] * (size - len(n)) for n in (ours, numbers(wanted)))
        if not {">=": mine >= its, "<=": mine <= its, "<": mine < its, ">": mine > its}[sign]:
            return False
    return True


def _before(newest: str, versions: Sequence[str]) -> list[str]:
    """The older ones, the last of the series before it first."""
    past = sorted({v for v in versions if numbers(v) < numbers(newest)}, key=numbers, reverse=True)
    series = numbers(newest)[:2]
    return sorted(past, key=lambda version: numbers(version)[:2] == series)  # sorted() is stable


def _of_gem(name: str, here: str, get: Callable[[str], bytes]) -> Older | None:
    releases = {
        one["number"]: str(one.get("ruby_version") or "")
        for one in json.loads(get(f"https://rubygems.org/api/v1/versions/{name}.json"))
        if one["platform"] == "ruby" and not one["prerelease"]
    }
    newest = max(releases, key=numbers)
    if not allows(releases[newest], here):
        fit = [v for v, asks in releases.items() if allows(asks, here)]
        return Older(max(fit, key=numbers), newest, f"{newest} wants Ruby {releases[newest]}")
    for version in _before(newest, list(releases)):
        if allows(releases[version], here):
            return Older(version, newest, f"{newest} does not build here")
    return None


def _of_cran(name: str, here: str, get: Callable[[str], bytes]) -> Older | None:
    listed = get(f"{CRAN}/src/contrib/Archive/{name}/").decode(errors="replace")
    versions = re.findall(rf'href="{re.escape(name)}_({_VERSION})\.tar\.gz"', listed)
    index = gzip.decompress(get(f"{CRAN}/src/contrib/PACKAGES.gz")).decode(errors="replace")
    record = re.search(rf"^Package: {re.escape(name)}\n(?:.+\n?)*", index, re.M)
    said = record[0] if record else ""
    now = re.search(rf"^Version: ({_VERSION})", said, re.M)
    if not now:  # CRAN took it away, and has its releases still
        past = sorted(versions, key=numbers, reverse=True)
        why, newest = "CRAN has only older releases of it", ""
    elif allows(wanted := _r_of(said), here):
        past, newest = _before(now[1], versions), now[1]
        why = f"{newest} does not build here"
    else:
        past, newest = sorted(versions, key=numbers, reverse=True), now[1]
        why = f"{newest} wants R {wanted}"
    for version in past[:MAX_READ]:
        address = f"{CRAN}/src/contrib/Archive/{name}/{name}_{version}.tar.gz"
        about = _description(get(address), name)
        if allows(_r_of(about), here):
            fields = ",".join(names for _, names in _R_FIELD.findall(about))
            brings = _NAME.findall(re.sub(r"\([^)]*\)", "", fields))
            others = list(dict.fromkeys(other for other in brings if other != "R"))
            return Older(version, newest, why, address, others)
    return None


def _r_of(description: str) -> str:
    depends = "".join(names for key, names in _R_FIELD.findall(description) if key == "Depends")
    found = re.search(r"(?:^|[\s,])R\s*\(([^)]*)\)", depends)
    return found[1].strip() if found else ""


def _description(archive: bytes, name: str) -> str:
    with tarfile.open(fileobj=io.BytesIO(archive)) as files:
        file = files.extractfile(f"{name}/DESCRIPTION")
        return file.read(MAX_SOURCE).decode(errors="replace") if file else ""
