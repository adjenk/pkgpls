"""Names that a language or a framework loads by itself, in the words of each tool."""

import pytest
from mapbuilder import write_map

import build_modules
from pkgpls import cli, distro, hook
from pkgpls.distro import find_distro
from pkgpls.survey import errors_in, names_in, provider

# (what the tool prints, the name, Debian 13's package, Fedora 45's)
SAID = [
    (
        "Can't locate XML/Parser.pm in @INC (you may need to install the XML::Parser module)",
        "perl:XML::Parser",
        "libxml-parser-perl",
        "perl-XML-Parser",
    ),
    ("Can't locate FindBin.pm in @INC", "perl:FindBin", "perl-modules-5.40", "perl-FindBin"),
    (
        "ModuleNotFoundError: No module named 'gi'",
        "python:gi",
        "python3-gi",
        "python3-gobject-base",
    ),
    (
        "ValueError: Namespace Gtk not available for version 4.0",
        "typelib:Gtk-4.0",
        "gir1.2-gtk-4.0",
        "gtk4",
    ),
    (
        "Error: Requiring Gtk, version 4.0: Typelib file for namespace 'Gtk', version '4.0'"
        " not found",
        "typelib:Gtk-4.0",
        "gir1.2-gtk-4.0",
        "gtk4",
    ),
    (
        "ImportError: cannot import name Gtk, introspection typelib not found",
        "typelib:Gtk",
        "gir1.2-gtk-4.0",
        "gtk4",
    ),
    (
        "  - a/b 1.0 requires ext-gd * -> it is missing from your system. Install or enable PHP's",
        "php:gd",
        "php8.4-gd",
        "php-gd",
    ),
    (
        "PHP Fatal error:  Uncaught Error: Call to undefined function mb_strlen()",
        "php:mbstring",
        "php8.4-mbstring",
        "php-mbstring",
    ),
    (
        "! LaTeX Error: File `siunitx.sty' not found.",
        "tex:siunitx.sty",
        "texlive-science",
        "texlive-siunitx",
    ),
    (
        "Fatal Error: Cannot open module file 'netcdf.mod' for reading at (1): No such file or"
        " directory",
        "fortran:netcdf.mod",
        "libnetcdff-dev",
        "netcdf-fortran-devel",
    ),
    (
        'WARNING: erroneous pipeline: no element "vp8enc"',
        "gst:vp8enc",
        "gstreamer1.0-plugins-good",
        "gstreamer1-plugins-good",
    ),
    (
        "** (Mix) Could not start application odbc: could not find application file: odbc.app",
        "erlang:odbc",
        "erlang-odbc",
        "erlang-odbc",
    ),
    (
        "GLib-GIO-ERROR **: Settings schema 'org.gnome.desktop.interface' is not installed",
        "schema:org.gnome.desktop.interface",
        "gsettings-desktop-schemas",
        "gsettings-desktop-schemas",
    ),
]


@pytest.mark.parametrize(("text", "name", "debian", "fedora"), SAID)
def test_module_is_read_and_answered(text, name, debian, fedora):
    assert errors_in(text, probes=True) == [name]
    assert provider(name, find_distro("debian:13")) == debian
    assert provider(name, find_distro("fedora:45")) == fedora
    assert hook.might_be_missing(text)


@pytest.mark.parametrize(
    ("text", "names"),
    [
        (
            "The virtual environment was not created successfully because ensurepip is not\n"
            "available.  On Debian/Ubuntu systems",
            ["python:ensurepip"],
        ),
        (
            "-- The following required packages were not found:\n\n - gtk+-3.0\n - libsecret-1\n",
            ["gtk+-3.0.pc", "libsecret-1.pc"],
        ),
        (
            "rejecting: cairo-0.13 (conflict: pkg-config package cairo-any, not found in the"
            " pkg-config database)",
            ["cairo.pc"],
        ),
        (
            "rejecting: x-1 (conflict: pkg-config package gtk+-3.0->=3.24, not found in the"
            " pkg-config database)",
            ["gtk+-3.0.pc"],
        ),
        (
            "ERROR:  The following required tools (as specified by HOSTTOOLS) appear to be"
            " unavailable in PATH, please install them in order to proceed:\n  chrpath diffstat",
            ["bin:chrpath", "bin:diffstat"],
        ),
        ("configure.ac:12: error: possibly undefined macro: AC_PROG_LIBTOOL", ["bin:libtoolize"]),
        (
            "./configure: line 4321: syntax error near unexpected token `FOO,'\n"
            "./configure: line 4321: `PKG_CHECK_MODULES(FOO, foo)'",
            ["bin:pkg-config"],
        ),
        (
            "The following system packages will first need to be installed:\n"
            "    libgmp-dev pkg-config",
            ["package:libgmp-dev", "package:pkg-config"],
        ),
        (
            "warning: you may be able to install gtk4 using your system-packager:\n"
            "    apt-get install libgtk-4-dev",
            ["package:libgtk-4-dev"],
        ),
        ('** (Mix) "make" not found in the path.', ["bin:make"]),
        ("ValueError: Namespace Gtk not available", ["typelib:Gtk"]),
        (
            "Fatal Error: Cannot open module file \N{LEFT SINGLE QUOTATION MARK}netcdf.mod"
            "\N{RIGHT SINGLE QUOTATION MARK} for reading at (1): No such file or directory",
            ["fortran:netcdf.mod"],
        ),
        (
            "ModuleNotFoundError: Install the python3-tkinter RPM package to use the 'tkinter'"
            " module",
            ["package:python3-tkinter"],
        ),
        ("fuse: failed to exec fusermount3: No such file or directory", ["bin:fusermount3"]),
    ],
)
def test_tools_that_say_it_in_their_own_words(text, names):
    assert errors_in(text, probes=True) == names
    assert hook.might_be_missing(text)


@pytest.mark.parametrize(
    ("text", "name", "package"),
    [
        (
            "pytesseract.pytesseract.TesseractNotFoundError: tesseract is not installed or it's not"
            " in your PATH. See README file for more information.",
            "bin:tesseract",
            "tesseract-ocr",
        ),
        (
            "pdf2image.exceptions.PDFInfoNotInstalledError: Unable to get page count. Is poppler"
            " installed and in PATH?",
            "bin:pdfinfo",
            "poppler-utils",
        ),
        (
            "ExecutableNotFound: failed to execute PosixPath('dot'), make sure the Graphviz"
            " executables are on your systems' PATH",
            "bin:dot",
            "graphviz",
        ),
        ("RuntimeWarning: Couldn't find ffmpeg or avconv - defaulting", "bin:ffmpeg", "ffmpeg"),
        ("ImportError: failed to find libmagic.  Check", "libmagic.so.1", "libmagic1t64"),
        ("ImportError: Unable to find zbar shared library", "libzbar.so.0", "libzbar0t64"),
        (
            "sdl2.dll.DLLError: could not find any library for SDL2 (PYSDL2_DLL_PATH: unset)",
            "libSDL2-2.0.so.0",
            "libsdl2-2.0-0",
        ),
        ("usb.core.NoBackendError: No backend available", "libusb-1.0.so.0", "libusb-1.0-0"),
        ("Message: 'chromedriver' executable needs to be in PATH.", "bin:chromedriver", None),
        ("but 'git-lfs' was not found on your path.", "bin:git-lfs", "git-lfs"),
        ("ERROR: jq is required but it's not installed. Aborting.", "bin:jq", "jq"),
        ("You must have 'intltoolize' installed to build this", "bin:intltoolize", "intltool"),
        (
            "to use the 'ssh' connection type with passwords, you must install the sshpass program",
            "bin:sshpass",
            "sshpass",
        ),
        ("WARNING: 'makeinfo' is missing on your system.", "bin:makeinfo", "texinfo"),
        ("FailedToExecuteCommand `'gs' -sstdout=%stderr", "bin:gs", "ghostscript"),
        ("xvfb-run: error: xauth command not found", "bin:xauth", "xauth"),
    ],
)
def test_wrappers_of_a_program_or_library_name_it(text, name, package):
    assert errors_in(text, probes=False) == [name]
    assert hook.might_be_missing(text)
    if package:
        assert provider(name, find_distro("debian:13")) == package


@pytest.mark.parametrize(
    "text",
    [
        # pip's to install: the distribution's package would not be seen in a virtual environment
        "ModuleNotFoundError: No module named 'requests'",
        "ModuleNotFoundError: No module named 'app.settings'",
        # the program's own function
        "PHP Fatal error:  Uncaught Error: Call to undefined function render_page()",
        "a.sh: line 3: syntax error near unexpected token `fi'\na.sh: line 3: `fi'",
        "configure.ac:9: error: possibly undefined macro: MY_CHECK",
    ],
)
def test_what_no_package_brings_names_nothing(text):
    assert errors_in(text, probes=False) == []


def test_name_can_be_asked_for_directly():
    assert names_in("perl:XML::Parser") == ["perl:XML::Parser"]


def test_package_with_only_modules_is_known_by_its_name_in_other_releases():
    fedora = find_distro("fedora:45")
    assert provider("package:libxml-parser-perl", fedora) == "perl-XML-Parser"
    assert provider("package:python3-gi", fedora) == "python3-gobject-base"


def test_newest_typelib_answers_when_no_version_was_asked(tmp_path, monkeypatch):
    monkeypatch.setattr(distro, "DATA", tmp_path)
    (tmp_path / "modules").mkdir()
    write_map(tmp_path / "debian-13.txt.gz", {"libz.so.1": "zlib1g"})
    typelibs = {"typelib:Soup-2.4": "old", "typelib:Soup-3.0": "new", "typelib:SoupX-9.0": "no"}
    write_map(tmp_path / "modules" / "debian-13.txt.gz", typelibs)
    assert provider("typelib:Soup", find_distro("debian:13")) == "new"


def test_answer_says_what_the_name_is_and_warns_about_virtual_environments(capsys):
    cli.main(["find", "--distro", "fedora:45", "No module named 'gi'"])
    out = capsys.readouterr().out
    assert "Python module gi" in out and "python3-gobject-base" in out
    assert "--system-site-packages" in out
    cli.main(["find", "--distro", "fedora:45", "No module named 'tkinter'"])
    assert "--system-site-packages" not in capsys.readouterr().out


@pytest.mark.parametrize(
    ("path", "names"),
    [
        ("usr/lib/x86_64-linux-gnu/perl5/5.40/XML/Parser.pm", ["perl:XML::Parser"]),
        ("usr/share/perl/5.40.1/FindBin.pm", ["perl:FindBin"]),
        ("usr/lib64/perl5/vendor_perl/XML/Parser.pm", ["perl:XML::Parser"]),
        (
            "usr/lib/perl5/vendor_perl/5.42.0/x86_64-linux-thread-multi/XML/Parser.pm",
            ["perl:XML::Parser"],
        ),
        ("usr/lib/python3/dist-packages/gi/__init__.py", ["python:gi"]),
        ("usr/lib/python3.13/tkinter/__init__.py", ["python:tkinter"]),
        (
            "usr/lib/python3/dist-packages/apt_pkg.cpython-313-x86_64-linux-gnu.so",
            ["python:apt_pkg"],
        ),
        ("usr/lib/python3/dist-packages/requests/__init__.py", []),
        ("usr/lib/x86_64-linux-gnu/girepository-1.0/Gtk-4.0.typelib", ["typelib:Gtk-4.0"]),
        ("usr/share/texlive/texmf-dist/tex/latex/siunitx/siunitx.sty", ["tex:siunitx.sty"]),
        ("usr/lib/php/20240924/gd.so", ["php:gd"]),
        ("usr/lib64/php/modules/gd.so", ["php:gd"]),
        ("usr/share/postgresql/17/extension/postgis-3.control", ["pgext:17/postgis"]),
        ("usr/share/pgsql/extension/pg_trgm.control", ["pgext:pg_trgm"]),
        ("usr/lib/erlang/lib/odbc-2.15/ebin/odbc.app", ["erlang:odbc"]),
        ("usr/share/doc/perl/README", []),
    ],
)
def test_path_of_a_file_says_what_loads_it(path, names):
    assert list(build_modules.names_of_file(path)) == names


def test_module_comes_from_the_python_that_python3_is():
    pairs = [
        ("python:", "python313-base"),
        ("python:tkinter", "python316-tk"),
        ("python:tkinter", "python313-tk"),
    ]
    assert build_modules.build(pairs, {}) == {"python:tkinter": "python313-tk"}


def test_names_by_convention_count_only_when_the_package_exists():
    known = ["perl:XML::Parser", "perl:DBI", "php:gd"]
    alpine = ["perl-xml-parser", "php84-gd", "php85-gd"]
    index = build_modules.build(build_modules.by_convention(alpine, known), {})
    assert index == {"perl:XML::Parser": "perl-xml-parser", "php:gd": "php85-gd"}


def test_a_list_of_files_in_one_line_is_read_in_parts():
    import io

    text = "".join(f'<package name="p{n}"><file>/usr/é{n}</file></package>' for n in range(50))
    parts = list(build_modules._parts(io.BytesIO(text.encode()), b"<file", b"<package ", size=40))
    assert "".join(parts) == text
    assert all(part.count("<file>") == part.count("</file>") for part in parts)


def test_another_version_of_llvm_is_the_one_that_the_build_supports():
    said = """CMake Error at CMakeLists.txt:46 (message):
        LLVM CMake export states LLVM version is 19, llvmlite only officially
        supports 22."""
    assert names_in(said) == ["llvm:22"]
    assert provider("llvm:22", find_distro("debian:13")) == "llvm-22-dev"
    assert provider("llvm:22", find_distro("alpine:3.25")) == "llvm22-dev"
    assert provider("llvm:22", find_distro("debian:12")) is None  # it has no LLVM 22
