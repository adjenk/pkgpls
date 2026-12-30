"""Packages of CRAN that are compiled already, for the systems that Posit compiles them for.

The makers of RStudio publish them: neither CRAN nor the distribution did it. So what comes from
there is said, `--no-posit` or PKGPLS_NO_POSIT leaves it out, and what does not load is compiled
from CRAN. Two packages of R that took 85 s to compile on Debian 13 took 8 s.
"""

from __future__ import annotations

import os
import platform
import re
import urllib.request
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException

from .distro import Distro

NAME = "CRAN, compiled by Posit"
OFF = "PKGPLS_NO_POSIT"
_AT = "https://packagemanager.posit.co/cran/__linux__/{}/latest"
_SYSTEMS = {
    "debian:11": "bullseye",
    "debian:12": "bookworm",
    "debian:13": "trixie",
    "ubuntu:20.04": "focal",
    "ubuntu:22.04": "jammy",
    "ubuntu:24.04": "noble",
    "ubuntu:26.04": "resolute",
    "rhel:8": "centos8",
    "rhel:9": "rhel9",
    "rhel:10": "rhel10",
    "opensuse:15.6": "opensuse156",
}
_AT_ONCE = 16
_PATIENCE = 6  # seconds; without an answer it is compiled
# It answers with the source to an R that does not say its version and its system like this
SAYS_WHAT_IT_IS = (
    'options(HTTPUserAgent = sprintf("R/%s R (%s)", getRversion(), paste(getRversion(),'
    ' R.version["platform"], R.version["arch"], R.version["os"]))); '
)


def repository(distro: Distro) -> str:
    system = _SYSTEMS.get(distro.id)
    return _AT.format(system) if system and not os.environ.get(OFF) else ""


def compiled(at: str, versions: Mapping[str, str], package_of_r: str) -> set[str]:
    """Which of these it has compiled for the R of this version, which can be that of a package."""
    found = re.match(r"(?:\d+:)?(\d+\.\d+\.\d+)", package_of_r)
    if not (at and versions and found):
        return set()
    r, machine = found[1], platform.machine()
    agent = f"R/{r} R ({r} {machine}-pc-linux-gnu {machine} linux-gnu)"

    def is_compiled(one: tuple[str, str]) -> bool:
        address = f"{at}/src/contrib/{one[0]}_{one[1]}.tar.gz"
        asked = urllib.request.Request(  # noqa: S310
            address, method="HEAD", headers={"User-Agent": agent}
        )
        try:
            with urllib.request.urlopen(asked, timeout=_PATIENCE) as answer:  # noqa: S310
                return str(answer.headers.get("x-package-type")) == "binary"
        except (OSError, HTTPException, ValueError):
            return False

    with ThreadPoolExecutor(_AT_ONCE) as pool:
        answers = pool.map(is_compiled, versions.items())
        return {name for name, there in zip(versions, answers, strict=True) if there}
