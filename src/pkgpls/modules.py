"""Names of what a language or a framework loads by itself: perl:XML::Parser, php:gd,
typelib:Gtk-4.0. The maps in data/modules have their packages, see tools/build_modules.py."""

from __future__ import annotations

# Python modules that come with a component of the system, not from PyPI. For any other module the
# answer is pip, and a distro package would not even be seen in a virtual environment.
_FROM_THE_SYSTEM = """
    tkinter ensurepip distutils lib2to3 idlelib gi dbus apt apt_pkg apt_inst aptsources
    debconf dnf dnfpluginscore hawkey libdnf libdnf5 librepo rpm solv selinux semanage
    sepolgen seobject audit auparse seccomp capng LibAppArmor apparmor firewall nftables
    netplan tuned pacemaker snack volume_key dmidecode openscap_api bcc babeltrace bt2 lttng
    lldb guestfs hivex nbd rados rbd cephfs ceph_argparse samba ldb tdb talloc pysss
    SSSDConfig unbound avahi speechd pyatspi brlapi louis uno unohelper fontforge psMat
    pcbnew FreeCAD qgis paraview gnucash graph_tool mlt7 openshot gnuradio pmt osmosdr
    SoapySDR uhd bladerf Hamlib libcamera linuxcnc xapian svn libxml2
"""
SYSTEM_PYTHON = frozenset(_FROM_THE_SYSTEM.split())
_LABELS = {
    "python": "the Python module",
    "perl": "the Perl module",
    "php": "the PHP extension",
    "typelib": "the GObject typelib",
    "tex": "the LaTeX file",
    "gst": "the GStreamer element",
    "fortran": "the Fortran module",
    "schema": "the GSettings schema",
    "qml": "the QML module (Qt 6)",
    "qml5": "the QML module (Qt 5)",
    "dbus": "the D-Bus service",
    "erlang": "the Erlang application",
    "cmakepkg": "the CMake package",  # asked for as cmake:Name, see survey.provider
    "pgext": "the PostgreSQL extension",
}
KINDS = tuple(f"{kind}:" for kind in _LABELS)
VIRTUALENV = (
    "A virtual environment sees a Python module of the distribution only when it was made with"
    " --system-site-packages."
)


def is_module(name: str) -> bool:
    return name.startswith(KINDS)


def in_words(name: str) -> str:
    """the Perl module XML::Parser, for perl:XML::Parser."""
    kind, _, own = name.partition(":")
    if kind == "pgext":
        version, _, own = own.rpartition("/")
        own += f" for PostgreSQL {version}" if version else ""
    return f"{_LABELS[kind]} {own}"


def needs_system_python(name: str) -> bool:
    """Whether the note on virtual environments applies: not to the parts of Python itself."""
    split = ("tkinter", "ensurepip", "distutils", "lib2to3", "idlelib")
    return name.startswith("python:") and name.partition(":")[2] not in split
