"""What adjenk's run of tests/e2e/pip-source.sh on openSUSE Tumbleweed (#26) found."""

from __future__ import annotations

import pytest

from pkgpls.distro import find_distro
from pkgpls.survey import names_in, provider


@pytest.mark.parametrize("release", ["tumbleweed", "opensuse:16.0", "opensuse:15.6"])
def test_pg_config_is_in_the_server_package(release: str) -> None:
    (name,) = names_in("Error: pg_config executable not found.")
    assert provider(name, find_distro(release)) == "postgresql-server-devel"
    assert provider("libpq-fe.h", find_distro(release)) == "postgresql-devel"
    assert provider(name, find_distro("debian:13")) == "libpq-dev"
