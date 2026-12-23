import json

import pytest

import build_needs
from pkgpls import cli, hook
from pkgpls.distro import find_distro
from pkgpls.needs import _table, named, needs_of, normal, projects_in

MANIFESTS = [
    (
        "requirements-dev.txt",
        'psycopg2>=2.9\n# lxml\n-r other.txt\nplyvel ; python_version>"3"\nPy_YAML[x]==6\n',
        ["pypi:psycopg2", "pypi:plyvel", "pypi:py-yaml"],
    ),
    ("uv.lock", '[[package]]\nname = "lxml"\nversion = "6"\n', ["pypi:lxml"]),
    ("Cargo.lock", '[[package]]\nname = "openssl-sys"\nversion = "0.9"\n', ["crate:openssl-sys"]),
    ("Gemfile.lock", "GEM\n  specs:\n    pg (1.5)\n      racc (~> 1)\n", ["gem:pg"]),
    ("Gemfile", "source 'x'\ngem 'pg', '~> 1'\n", ["gem:pg"]),
    (
        "go.mod",
        "module example.com/x\n\nrequire (\n\tgithub.com/mattn/go-sqlite3 v1.14.0\n)\n",
        ["go:github.com/mattn/go-sqlite3"],
    ),
    (
        "DESCRIPTION",
        "Package: x\nTitle: Fast, sf\nImports:\n    curl (>= 5),\n    sf\nSuggests:\n    xml2\n",
        ["cran:curl", "cran:sf"],
    ),
    ("cpanfile", "requires 'DBD::Pg', '3';\n", ["cpan:dbd-pg"]),
    ("package.json", '{"dependencies": {"sqlite3": "^5"}, "name": "x"}', ["npm:sqlite3"]),
    (
        "package-lock.json",
        '{"packages": {"": {}, "node_modules/a/node_modules/sqlite3": {}}}',
        ["npm:sqlite3"],
    ),
    ("package.json", "[" * 100_000, []),
    ("README.txt", "psycopg2\n", []),
]


@pytest.mark.parametrize(("name", "text", "projects"), MANIFESTS)
def test_manifests(tmp_path, name, text, projects):
    (tmp_path / name).write_text(text)
    assert projects_in(tmp_path) == projects


def test_pyproject(tmp_path):
    text = '[project]\nname = "x"\ndependencies = ["pycairo", "h5py>=3", "lxml[html5]"]\n'
    (tmp_path / "pyproject.toml").write_text(text)
    assert {"pypi:pycairo", "pypi:h5py", "pypi:lxml"} <= set(projects_in(tmp_path))


@pytest.mark.parametrize("name", [name for name, _, _ in MANIFESTS] + ["pyproject.toml", "x.cabal"])
@pytest.mark.parametrize("hostile", ["a" * 300_000, " " * 300_000, '"' * 300_000, "a," * 150_000])
def test_hostile_manifests_are_read_fast(tmp_path, name, hostile):
    import time

    (tmp_path / name).write_text(hostile)
    start = time.perf_counter()
    projects_in(tmp_path)
    assert time.perf_counter() - start < 5


@pytest.mark.parametrize(
    ("project", "distro", "package"),
    [
        ("psycopg2", "debian:13", "libpq-dev"),
        ("psycopg2", "fedora:45", "libpq-devel"),
        ("psycopg2", "arch", "postgresql-libs"),
        ("psycopg2", "tumbleweed", "postgresql-server-devel"),  # with pg_config
        ("psycopg2", "opensuse:16.0", "postgresql-server-devel"),
        ("onnx", "fedora:45", "git-core"),
        ("plyvel", "fedora:45", "leveldb-devel"),  # by its header: it has no pkg-config module
        ("crate:openssl-sys", "alpine:3.25", "openssl-dev"),
        ("crate:openssl-sys", "tumbleweed", "libopenssl-devel"),  # and not AWS-LC's or LibreSSL's
        ("gem:mysql2", "debian:13", "libmariadb-dev-compat"),  # behind default-libmysqlclient-dev
        ("torch-cluster", "debian:13", "libtorch-dev"),  # its own names, also with no known file
        ("cran:sf", "ubuntu:24.04", "libgdal-dev"),
        ("cpan:XML::Parser", "void", "expat-devel"),
    ],
)
def test_needs(project, distro, package):
    [found] = needs_of([named(project)], find_distro(distro)).values()
    assert package in found.values()


def test_a_project_outside_the_map_is_named_not_left_out(capsys):
    # An agent took the list for the whole answer, and Wand was not in it
    assert cli.main(["needs", "pylibmc", "Wand", "--distro", "debian:13"]) == 0
    out = " ".join(capsys.readouterr().out.split())
    assert "cannot say whether they need a system package: pypi:wand." in out
    assert cli.main(["needs", "pylibmc", "Wand", "--distro", "debian:13", "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["not_known"] == ["pypi:wand"]
    assert cli.main(["needs", *(f"p{i}" for i in range(20)), "--distro", "debian:13"]) == 0
    assert "and 8 more" in " ".join(capsys.readouterr().out.split())


def test_xmlsec_needs_an_lxml_of_the_same_libxml2(capsys):
    # On Debian 13 pip installs it, and the import fails; on Fedora 45 the link does
    assert cli.main(["needs", "xmlsec", "--distro", "fedora:45"]) == 0
    out = capsys.readouterr().out
    assert "libtool-ltdl-devel" in out and "libxslt-devel" in out
    assert "xmlsec1-openssl" in out  # opened by name when the module loads
    assert "--no-binary lxml --no-binary xmlsec" in out
    error = "xmlsec.InternalError: (-1, 'lxml & xmlsec libxml2 library version mismatch')"
    assert hook.might_be_missing(error)
    assert cli.main(["find", error]) == 1
    assert "--no-binary lxml --no-binary xmlsec" in " ".join(capsys.readouterr().out.split())


def test_pure_python_needs_nothing():
    assert needs_of([named("requests")], find_distro("debian:13")) == {}


def test_every_entry_of_the_map_can_be_read():
    table = _table()
    assert len(table) > 1000
    assert all(table[name].split() for name in table)


def test_command(tmp_path, capsys):
    (tmp_path / "requirements.txt").write_text("psycopg2\nrequests\n")
    assert cli.main(["needs", str(tmp_path), "--distro", "debian:13", "--format", "packages"]) == 0
    assert capsys.readouterr().out == "libpq-dev\npkgconf\n"
    assert cli.main(["needs", str(tmp_path), "--distro", "debian:13", "--format", "json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["read"] == 2 and report["projects"] == {
        "pypi:psycopg2": {"libpq-dev": "libpq-dev"}
    }
    assert cli.main(["needs", "requests", "--distro", "debian:13"]) == 0
    assert "none is known" in capsys.readouterr().out
    assert cli.main(["needs", str(tmp_path / "gone.txt"), "--distro", "debian:13"]) == 2


def test_recipes():
    known = {"libpq-dev": "libpq-dev", "libleveldb-dev": "libleveldb-dev=leveldb/db.h"}
    behind = {"libldap2-dev": ["libpq-dev"]}
    declared = (
        "debhelper (>= 9), libpq-dev | postgresql, python3-dev, libleveldb-dev <!nocheck>,"
        " libldap2-dev, pkg-config, libleveldb-dev [!linux-any]"
    )
    assert build_needs.native(declared, behind, known) == ["libpq-dev", "pkgconf"]
    assert build_needs.native("libleveldb-dev", {}, known) == ["libleveldb-dev=leveldb/db.h"]
    line = "usr/lib/python3/dist-packages/pillow-11.1.dist-info/METADATA python/python3-pil"
    assert build_needs.python_projects([line]) == {"python3-pil": {"pillow"}}
    assert normal("DBD::Pg") == "dbd-pg" and normal("Py_YAML") == "py-yaml"


def test_names_without_files():
    packages = [
        {"Package": "libhdf5-mpi-dev", "Depends": "libhdf5-openmpi-dev, mpi-default-dev"},
        {"Package": "libldap-dev", "Provides": "libldap2-dev (= 2.6)"},
        {"Package": "libmysql-dev", "Depends": "libmariadb-dev-compat, libc6"},
    ]
    known = {name: name for name in ("libhdf5-openmpi-dev", "mpi-default-dev", "libldap-dev")}
    known["libmariadb-dev-compat"] = "libmariadb-dev-compat"
    empty = ["libhdf5-mpi-dev", "libldap2-dev", "libmysql-dev", "libboost-thread-dev", "gone-dev"]
    assert build_needs.behind_names(empty, packages, known) == {
        "libhdf5-mpi-dev": ["libhdf5-openmpi-dev", "mpi-default-dev"],
        "libldap2-dev": ["libldap-dev"],
        "libmysql-dev": ["libmariadb-dev-compat"],
        "libboost-thread-dev": ["libboost-thread-dev=boost/version.hpp"],
    }


def test_mcp_tool(tmp_path):
    from pkgpls import mcp

    (tmp_path / "Cargo.lock").write_text('[[package]]\nname = "openssl-sys"\n')
    arguments = {"projects": [str(tmp_path), "psycopg2"], "distro": "fedora:45"}
    report = mcp._run("needs_before_build", arguments)["structuredContent"]
    assert set(report["projects"]) == {"crate:openssl-sys", "pypi:psycopg2"}
    assert report["install"].startswith("dnf install -y libpq-devel openssl-devel")
    assert mcp._run("needs_before_build", {"projects": []})["isError"]
